import asyncio
import logging
from typing import Any, Callable, Dict, List
from dataclasses import dataclass
from enum import Enum
from src.core.time_utils import get_now

class EventType(Enum):
    PACKET_EVENT = "packet"
    FLOW_EVENT = "flow"
    ALERT_EVENT = "alert"
    LOG_EVENT = "log"
    STATS_EVENT = "stats"

@dataclass
class Event:
    type: EventType
    data: Any
    timestamp: Any = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = get_now()

class EventBus:
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable]] = {t: [] for t in EventType}
        self._queue = asyncio.Queue()
        self.logger = logging.getLogger("EventBus")
        self._running = False

    def subscribe(self, event_type: EventType, callback: Callable):
        self._subscribers[event_type].append(callback)
        self.logger.debug(f"Subscribed to {event_type.value}")

    async def publish(self, event: Event):
        await self._queue.put(event)

    async def _process_events(self):
        while self._running:
            event = await self._queue.get()
            subscribers = self._subscribers.get(event.type, [])
            
            tasks = []
            for callback in subscribers:
                if asyncio.iscoroutinefunction(callback):
                    tasks.append(callback(event))
                else:
                    try:
                        callback(event)
                    except Exception as e:
                        self.logger.error(f"Error in callback for {event.type.value}: {e}")
            
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
            
            self._queue.task_done()

    async def start(self):
        self._running = True
        asyncio.create_task(self._process_events())
        self.logger.info("Event Bus started")

    def stop(self):
        self._running = False
        self.logger.info("Event Bus stopped")

# Global Event Bus instance
bus = EventBus()
