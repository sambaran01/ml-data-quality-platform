import json
from io import BytesIO
from uuid import uuid4

import pytest
from app.adapters.notifier import (
    IncidentNotification,
    LogNotifier,
    SlackWebhookNotifier,
    notifier_from_environment,
)


def notification() -> IncidentNotification:
    return IncidentNotification(
        id=uuid4(),
        title="range check failed",
        description="value was outside its contract range",
        severity="CRITICAL",
        status="OPEN",
        occurrence_count=2,
        latest_quality_run_id=uuid4(),
    )


def test_slack_notifier_is_disabled_when_url_is_unset(monkeypatch) -> None:
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)

    assert SlackWebhookNotifier.from_environment() is None
    assert len(notifier_from_environment().notifiers) == 1


def test_log_notifier_includes_incident_and_idempotency_key(caplog) -> None:
    incident = notification()
    LogNotifier().notify(incident, "quality-run:123:failed")

    assert str(incident.id) in caplog.text
    assert "quality-run:123:failed" in caplog.text


def test_slack_webhook_posts_incident_summary(monkeypatch) -> None:
    captured = {}

    class Response(BytesIO):
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            self.close()

    def fake_urlopen(request, *, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("app.adapters.notifier.urlopen", fake_urlopen)
    incident = notification()
    SlackWebhookNotifier("https://hooks.example.invalid/secret").notify(incident, "event-key")

    request = captured["request"]
    payload = json.loads(request.data)
    assert request.method == "POST"
    assert request.get_header("Content-type") == "application/json"
    assert captured["timeout"] == 5
    assert str(incident.id) in payload["text"]
    assert "event-key" in payload["text"]


def test_slack_network_errors_propagate_for_worker_retry(monkeypatch) -> None:
    def fail(*_args, **_kwargs):
        raise OSError("network unavailable")

    monkeypatch.setattr("app.adapters.notifier.urlopen", fail)
    with pytest.raises(OSError, match="network unavailable"):
        SlackWebhookNotifier("https://hooks.example.invalid/secret").notify(
            notification(), "event-key"
        )
