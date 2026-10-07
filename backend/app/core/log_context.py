"""Context-local identifiers attached to structured log records."""

from contextvars import ContextVar

request_id_context: ContextVar[str] = ContextVar("request_id", default="-")
run_id_context: ContextVar[str] = ContextVar("run_id", default="-")
