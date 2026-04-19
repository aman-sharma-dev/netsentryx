import threading
import logging
import asyncio
from typing import Optional
from scapy.all import sniff, IP, TCP, UDP, ICMP
from src.core.time_utils import get_now
from src.events.event_bus import bus, Event, EventType

class PacketCapture:
    def __init__(self, interface: str):
        self.interface = interface
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.logger = logging.getLogger("PacketCapture")
        self.loop = asyncio.get_event_loop()

    def _packet_handler(self, packet):
        if not self.running:
            return

        try:
            if IP in packet:
                ip_layer = packet[IP]
                protocol = "OTHER"
                src_port = 0
                dst_port = 0
                flags = ""

                if TCP in packet:
                    protocol = "TCP"
                    src_port = packet[TCP].sport
                    dst_port = packet[TCP].dport
                    flags = str(packet[TCP].flags)
                elif UDP in packet:
                    protocol = "UDP"
                    src_port = packet[UDP].sport
                    dst_port = packet[UDP].dport
                elif ICMP in packet:
                    protocol = "ICMP"

                packet_data = {
                    "timestamp": get_now(),
                    "src_ip": ip_layer.src,
                    "dst_ip": ip_layer.dst,
                    "protocol": protocol,
                    "size": len(packet),
                    "src_port": src_port,
                    "dst_port": dst_port,
                    "flags": flags
                }
                
                # Use thread-safe way to publish to event bus
                self.loop.call_soon_threadsafe(
                    lambda: asyncio.create_task(bus.publish(Event(EventType.PACKET_EVENT, packet_data)))
                )
        except Exception as e:
            self.logger.error(f"Error handling packet: {e}")

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._run_sniff, daemon=True)
        self.thread.start()
        self.logger.info(f"Sniffing started on {self.interface}")

    def _run_sniff(self):
        try:
            sniff(iface=self.interface, prn=self._packet_handler, store=0, stop_filter=lambda x: not self.running)
        except Exception as e:
            self.logger.error(f"Sniffing failed: {e}")
            self.running = False

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=1)
        self.logger.info("Sniffing stopped")
