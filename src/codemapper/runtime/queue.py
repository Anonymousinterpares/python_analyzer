import collections
from typing import Any
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.runtime.queue")

class EventQueue:
    """
    Lock-free Single-Producer Single-Consumer Bounded Queue.
    Drops oldest events when full to prioritize application liveness 
    over trace completeness. Best strategy for production runtime tracing.
    """
    def __init__(self, maxlen: int = 100_000):
        self._queue: collections.deque[dict[str, Any]] = collections.deque(maxlen=maxlen)
        self.dropped_count = 0
        self.capacity = maxlen
        
    def push(self, event: dict[str, Any]) -> None:
        if len(self._queue) == self.capacity:
            self.dropped_count += 1
            if self.dropped_count % 1000 == 0:
                logger.warning(
                    "Runtime Event queue saturated, dropping events", 
                    dropped_count=self.dropped_count
                )
        self._queue.append(event)
        
    def pop_all(self) -> list[dict[str, Any]]:
        batch = []
        try:
            while True:
                batch.append(self._queue.popleft())
        except IndexError:
            pass
        return batch
