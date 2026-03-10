import collections
import threading
from typing import Any
from codemapper.core.logger import get_logger

logger = get_logger("codemapper.runtime.queue")

class EventQueue:
    """
    Thread-safe Bounded Queue for Runtime Tracing.
    Drops oldest events when full to prioritize application liveness.
    Uses surgical locking for the drop counter to maintain performance.
    """
    def __init__(self, maxlen: int = 100_000):
        self._queue: collections.deque[dict[str, Any]] = collections.deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self.dropped_count = 0
        self.capacity = maxlen
        
    def push(self, event: dict[str, Any]) -> None:
        should_log = False
        with self._lock:
            if len(self._queue) == self.capacity:
                self.dropped_count += 1
                if self.dropped_count % 1000 == 0:
                    should_log = True
            # deque.append is thread-safe in CPython, but we keep it in the lock
            # to ensure the dropped_count logic stays perfectly in sync with the queue state
            self._queue.append(event)
            
        if should_log:
            logger.warning(
                "Runtime Event queue saturated, dropping events", 
                dropped_count=self.dropped_count
            )
        
    def pop_all(self) -> list[dict[str, Any]]:
        batch = []
        with self._lock:
            try:
                while True:
                    batch.append(self._queue.popleft())
            except IndexError:
                pass
        return batch
