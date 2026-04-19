import random
import asyncio
from src.core.time_utils import get_now
from src.events.event_bus import bus, Event, EventType

async def simulate_traffic_async(duration: int = 3600):
    """
    Simulates dummy network packets for testing via event bus.
    """
    start_time = get_now()
    ips = ["192.168.1.10", "192.168.1.11", "192.168.1.12", "10.0.0.5", "10.0.0.6"]
    protocols = ["TCP", "UDP", "ICMP"]
    
    while True:
        src_ip = random.choice(ips)
        dst_ip = random.choice(ips)
        if src_ip == dst_ip: continue
            
        protocol = random.choice(protocols)
        packet = {
            "timestamp": get_now(),
            "src_ip": src_ip,
            "dst_ip": dst_ip,
            "protocol": protocol,
            "size": random.randint(64, 1500),
            "src_port": random.randint(1024, 65535),
            "dst_port": random.randint(20, 1024),
            "flags": "S" if protocol == "TCP" and random.random() > 0.8 else ""
        }
        
        await bus.publish(Event(EventType.PACKET_EVENT, packet))
        await asyncio.sleep(random.uniform(0.01, 0.1))
