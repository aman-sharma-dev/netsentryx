import logging
from typing import Dict, Any
from src.core.time_utils import get_now, diff_seconds
from src.events.event_bus import bus, Event, EventType

class AlertManager:
    def __init__(self, db_manager, deduplication_window: int = 300):
        self.db_manager = db_manager
        self.deduplication_window = deduplication_window
        # key: (rule_id, source_ip), value: last_alert_time
        self.recent_alerts: Dict[tuple, Any] = {}
        self.logger = logging.getLogger("AlertManager")

    async def handle_alert(self, event: Event):
        alert = event.data
        rule_id = alert['rule_id']
        source_ip = alert['source_ip']
        key = (rule_id, source_ip)
        
        now = get_now()
        if key in self.recent_alerts:
            last_alert_time = self.recent_alerts[key]
            if diff_seconds(now, last_alert_time) < self.deduplication_window:
                return # Deduplicated

        self.recent_alerts[key] = now
        self.logger.warning(f"NEW ALERT: {alert['rule_name']} from {source_ip}")
        
        # Save to DB
        try:
            saved_alert = self.db_manager.add_alert(alert)
            # We could publish a PERSISTED_ALERT_EVENT if needed, but for now we'll just use the ALERT_EVENT
        except Exception as e:
            self.logger.error(f"Failed to save alert: {e}")

    async def start(self):
        bus.subscribe(EventType.ALERT_EVENT, self.handle_alert)
        self.logger.info("Alert Manager started")
