import json
import logging

from app.core.log_context import request_id_context, run_id_context
from app.core.logging import JsonFormatter


def test_json_formatter_emits_correlation_ids_and_structured_fields():
    request_token = request_id_context.set("request-123")
    run_token = run_id_context.set("run-456")
    try:
        record = logging.LogRecord(
            "app.test", logging.INFO, "test.py", 10, "quality gate completed", (), None
        )
        record.decision = "BLOCK"

        payload = json.loads(JsonFormatter().format(record))

        assert payload["request_id"] == "request-123"
        assert payload["run_id"] == "run-456"
        assert payload["decision"] == "BLOCK"
        assert payload["message"] == "quality gate completed"
    finally:
        run_id_context.reset(run_token)
        request_id_context.reset(request_token)
