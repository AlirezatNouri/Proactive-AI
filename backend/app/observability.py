from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


request_id_context: ContextVar[str | None] = ContextVar("request_id", default=None)
worker_context: ContextVar[str | None] = ContextVar("worker_name", default=None)


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_request_id() -> str | None:
    return request_id_context.get()


def set_request_id(value: str | None) -> None:
    request_id_context.set(value)


def set_worker_name(value: str | None) -> None:
    worker_context.set(value)


def get_worker_name() -> str | None:
    return worker_context.get()


def generate_request_id() -> str:
    return uuid4().hex


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": utc_timestamp(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": get_request_id(),
            "worker": get_worker_name(),
        }
        if hasattr(record, "event_type"):
            payload["event_type"] = record.event_type
        if hasattr(record, "extra_data"):
            payload["extra"] = record.extra_data
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    root_logger = logging.getLogger()
    if getattr(root_logger, "_structured_logging_configured", False):
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
    root_logger._structured_logging_configured = True  # type: ignore[attr-defined]


def log_event(logger: logging.Logger, level: int, message: str, *, event_type: str, **extra_data: Any) -> None:
    logger.log(level, message, extra={"event_type": event_type, "extra_data": extra_data})
