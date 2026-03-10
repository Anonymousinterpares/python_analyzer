import sys
import logging
import threading
import structlog
from typing import Any, Callable, cast

_tracing_active = threading.local()

def guarded_trace(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator to prevent recursive tracing from logger calls and internal logic."""
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if getattr(_tracing_active, "inside", False):
            return
        _tracing_active.inside = True
        try:
            return func(*args, **kwargs)
        finally:
            _tracing_active.inside = False
    return wrapper

def setup_logging(level: int = logging.INFO) -> None:
    """Initialize structured JSON logging for machine parsing and robust telemetry."""
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))
