import asyncio
import logging
import argparse
import signal
from src.core.config_loader import ConfigLoader
from src.core.logger import setup_logger
from src.database.manager import DatabaseManager
from src.events.event_bus import bus
from src.flows.capture import PacketCapture
from src.flows.processor import FlowProcessor
from src.alerts.detection import DetectionEngine
from src.alerts.manager import AlertManager
from src.dashboard.server import app
import uvicorn

class NetSentryx:
    def __init__(self, simulate=False):
        self.simulate = simulate
        self.config = ConfigLoader()
        self.db = DatabaseManager(self.config.get_system_config().get('storage_path'))
        
        # Global Logger
        self.logger = setup_logger("NetSentryx", self.db)
        self.logger.info("Initializing NetSentryx PRO...")

        # Modules
        self.flow_processor = FlowProcessor(self.config.get_processing_config().get('aggregation_interval', 5))
        self.detection_engine = DetectionEngine(self.config.get_rules())
        self.alert_manager = AlertManager(self.db, self.config.get_alerting_config().get('deduplication_window', 300))
        
        if not self.simulate:
            interface = self.config.get_system_config().get('interface', 'Wi-Fi')
            self.capture = PacketCapture(interface)
        
        # Attach DB and AlertManager to app state for API access
        app.state.db_manager = self.db
        app.state.alert_manager = self.alert_manager

    async def start(self):
        # 1. Start Event Bus
        await bus.start()

        # 2. Start Modules
        await self.flow_processor.start()
        await self.detection_engine.start()
        await self.alert_manager.start()

        if self.simulate:
            from src.utils.traffic_sim import simulate_traffic_async
            asyncio.create_task(simulate_traffic_async(3600))
        else:
            self.capture.start()

        # 3. Start Dashboard
        dash_cfg = self.config.get_dashboard_config()
        config = uvicorn.Config(app, host=dash_cfg.get('host'), port=dash_cfg.get('port'), log_level="info")
        server = uvicorn.Server(config)
        await server.serve()

    def stop(self):
        self.logger.info("Shutting down...")
        bus.stop()
        if not self.simulate:
            self.capture.stop()
        self.flow_processor.stop()

async def main():
    parser = argparse.ArgumentParser(description="NetSentryx PRO")
    parser.add_argument("--simulate", action="store_true")
    args = parser.parse_args()

    system = NetSentryx(simulate=args.simulate)
    
    # Handle signals
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, system.stop)

    await system.start()

if __name__ == "__main__":
    asyncio.run(main())
