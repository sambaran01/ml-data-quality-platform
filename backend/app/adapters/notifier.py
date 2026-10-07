"""Incident notification interface with log and optional Slack webhook adapters."""

import json
import logging
import os
from dataclasses import dataclass
from typing import Protocol
from urllib.request import Request, urlopen
from uuid import UUID

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IncidentNotification:
    """Detached, minimal incident data safe to send to external notifiers."""

    id: UUID
    title: str
    description: str
    severity: str
    status: str
    occurrence_count: int
    latest_quality_run_id: UUID


class Notifier(Protocol):
    """Send an incident notification without owning incident persistence."""

    def notify(self, incident: IncidentNotification, idempotency_key: str) -> None: ...


class LogNotifier:
    """Write incident details to the worker's configured application log."""

    def notify(self, incident: IncidentNotification, idempotency_key: str) -> None:
        logger.warning(
            "incident notification key=%s id=%s severity=%s title=%s occurrences=%s",
            idempotency_key,
            incident.id,
            incident.severity,
            incident.title,
            incident.occurrence_count,
        )


class SlackWebhookNotifier:
    """Post concise incident summaries to a Slack incoming webhook."""

    def __init__(self, webhook_url: str, *, timeout_seconds: float = 5) -> None:
        self.webhook_url = webhook_url
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_environment(cls) -> "SlackWebhookNotifier | None":
        """Disable the Slack adapter unless its secret URL is explicitly configured."""
        webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
        return cls(webhook_url) if webhook_url else None

    def notify(self, incident: IncidentNotification, idempotency_key: str) -> None:
        """Raise on network or HTTP errors so the outbox worker can retry delivery."""
        body = {
            "text": (
                f"[{incident.severity}] {incident.title} (incident {incident.id})\n"
                f"{incident.description}\n"
                f"Occurrences: {incident.occurrence_count}; event: {idempotency_key}"
            )
        }
        request = Request(
            self.webhook_url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout_seconds) as response:
            if response.status >= 400:
                raise RuntimeError(f"Slack webhook returned HTTP {response.status}")


class CompositeNotifier:
    """Deliver through every configured notifier and surface failures for retry."""

    def __init__(self, notifiers: list[Notifier]) -> None:
        self.notifiers = notifiers

    def notify(self, incident: IncidentNotification, idempotency_key: str) -> None:
        for notifier in self.notifiers:
            notifier.notify(incident, idempotency_key)


def notifier_from_environment() -> CompositeNotifier:
    """Always enable log notification and opt into Slack only when configured."""
    notifiers: list[Notifier] = [LogNotifier()]
    slack = SlackWebhookNotifier.from_environment()
    if slack is not None:
        notifiers.append(slack)
    return CompositeNotifier(notifiers)
