"""JSON logging shared by the HTTP process and outbox worker."""

import json
import logging
from datetime import UTC, datetime

from app.core.log_context import request_id_context, run_id_context


class JsonFormatter(logging.Formatter):
    """Render each record as one JSON object for log shippers and local inspection."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", request_id_context.get()),
            "run_id": getattr(record, "run_id", run_id_context.get()),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        for field in (
            "http_method",
            "http_path",
            "status_code",
            "event_id",
            "outcome",
            "decision",
        ):
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        return json.dumps(payload, ensure_ascii=True)


def configure_json_logging(level: str = "INFO") -> None:
    """Use a consistent JSON format without replacing handlers installed by a host."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    if not root.handlers:
        root.addHandler(logging.StreamHandler())
    for handler in root.handlers:
        handler.setFormatter(JsonFormatter())
