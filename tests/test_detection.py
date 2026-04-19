import unittest
from src.detection import DetectionEngine
from src.flow_processor import FlowProcessor

class TestDetection(unittest.TestCase):
    def setUp(self):
        self.rules = [
            {
                "id": "port_scanning",
                "name": "Port Scanning Detected",
                "enabled": True,
                "severity": "high",
                "condition": {"unique_ports_threshold": 5},
                "description": "Port scan test"
            }
        ]
        self.engine = DetectionEngine(self.rules)

    def test_port_scan_detection(self):
        # Simulate a flow with 6 unique destination ports
        flow = {
            "src_ip": "192.168.1.100",
            "dst_ip": "192.168.1.1",
            "protocol": "TCP",
            "packet_count": 6,
            "byte_count": 600,
            "unique_src_ports": 1,
            "unique_dst_ports": 6,
            "packet_rate": 1.2,
            "avg_packet_size": 100,
            "flags": ["S"],
            "timestamp": 1600000000
        }
        alerts = self.engine.analyze_flows([flow])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]['rule_id'], "port_scanning")

if __name__ == '__main__':
    unittest.main()
