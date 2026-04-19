import logging
import asyncio
from collections import defaultdict
from typing import Dict, List, Any
from src.core.time_utils import get_now, diff_seconds
from src.events.event_bus import bus, Event, EventType

class FlowProcessor:
    def __init__(self, aggregation_interval: int = 5):
        self.aggregation_interval = aggregation_interval
        self.logger = logging.getLogger("FlowProcessor")
        self.flows = defaultdict(lambda: {
            "packet_count": 0,
            "byte_count": 0,
            "src_ports": set(),
            "dst_ports": set(),
            "flags": set(),
            "start_time": get_now(),
            "last_seen": get_now()
        })
        self.last_flush = get_now()
        self.running = False

    async def handle_packet(self, event: Event):
        packet_data = event.data
        key = (packet_data["src_ip"], packet_data["dst_ip"], packet_data["protocol"])
        flow = self.flows[key]
        
        flow["packet_count"] += 1
        flow["byte_count"] += packet_data["size"]
        flow["src_ports"].add(packet_data["src_port"])
        flow["dst_ports"].add(packet_data["dst_port"])
        if packet_data["flags"]:
            flow["flags"].add(packet_data["flags"])
        flow["last_seen"] = packet_data["timestamp"]

    async def flush_loop(self):
        while self.running:
            await asyncio.sleep(1)
            now = get_now()
            if diff_seconds(now, self.last_flush) >= self.aggregation_interval:
                await self._flush(now)

    async def _flush(self, now):
        aggregated_data = []
        duration_since_flush = diff_seconds(now, self.last_flush)
        
        if duration_since_flush <= 0:
            duration_since_flush = 0.001

        for key, stats in list(self.flows.items()):
            src_ip, dst_ip, protocol = key
            
            flow_summary = {
                "timestamp": now,
                "source_ip": src_ip,
                "dest_ip": dst_ip,
                "protocol": protocol,
                "packet_count": stats["packet_count"],
                "byte_count": stats["byte_count"],
                "unique_src_ports": len(stats["src_ports"]),
                "unique_dst_ports": len(stats["dst_ports"]),
                "packet_rate": stats["packet_count"] / duration_since_flush,
                "avg_packet_size": stats["byte_count"] / stats["packet_count"] if stats["packet_count"] > 0 else 0,
                "flags": list(stats["flags"])
            }
            aggregated_data.append(flow_summary)

        self.flows.clear()
        self.last_flush = now

        if aggregated_data:
            await bus.publish(Event(EventType.FLOW_EVENT, aggregated_data))

    async def start(self):
        self.running = True
        bus.subscribe(EventType.PACKET_EVENT, self.handle_packet)
        asyncio.create_task(self.flush_loop())
        self.logger.info("Flow Processor started")

    def stop(self):
        self.running = False
        self.logger.info("Flow Processor stopped")
