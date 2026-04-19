import logging
from typing import List, Dict, Any
from src.events.event_bus import bus, Event, EventType

class DetectionEngine:
    def __init__(self, rules: List[Dict[str, Any]]):
        self.rules = [r for r in rules if r.get('enabled', True)]
        self.logger = logging.getLogger("DetectionEngine")

    async def handle_flows(self, event: Event):
        flow_summaries = event.data
        alerts = []
        for flow in flow_summaries:
            for rule in self.rules:
                alert = self._check_rule(rule, flow)
                if alert:
                    alerts.append(alert)
        
        if alerts:
            for alert in alerts:
                await bus.publish(Event(EventType.ALERT_EVENT, alert))

    def _check_rule(self, rule: Dict[str, Any], flow: Dict[str, Any]) -> Any:
        rule_id = rule['id']
        condition = rule['condition']
        
        if rule_id == "port_scanning":
            if flow['unique_dst_ports'] >= condition['unique_ports_threshold']:
                return self._create_alert(rule, flow, {"unique_ports": flow['unique_dst_ports']})

        elif rule_id == "syn_flood":
            if flow['protocol'] == "TCP" and "S" in "".join(flow['flags']):
                if flow['packet_rate'] > condition.get('packet_rate_threshold', 10):
                     return self._create_alert(rule, flow, {"packet_rate": flow['packet_rate'], "flags": flow['flags']})

        elif rule_id == "traffic_spike":
            if flow['packet_rate'] >= condition['packet_rate_threshold']:
                return self._create_alert(rule, flow, {"packet_rate": flow['packet_rate']})

        elif rule_id == "excessive_connections":
            if flow['packet_count'] >= condition['connection_count_threshold']:
                return self._create_alert(rule, flow, {"packet_count": flow['packet_count']})

        return None

    def _create_alert(self, rule: Dict[str, Any], flow: Dict[str, Any], metrics: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "rule_id": rule['id'],
            "rule_name": rule['name'],
            "source_ip": flow['src_ip'] if 'src_ip' in flow else flow.get('source_ip'),
            "severity": rule['severity'],
            "description": rule['description'],
            "metrics": metrics,
            "timestamp": flow['timestamp']
        }

    async def start(self):
        bus.subscribe(EventType.FLOW_EVENT, self.handle_flows)
        self.logger.info("Detection Engine started")
