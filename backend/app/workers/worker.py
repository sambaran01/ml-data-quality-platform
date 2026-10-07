"""Run the PostgreSQL outbox consumer process."""

import argparse
import logging
import os
import time

from app.adapters.notifier import notifier_from_environment
from app.core.database import get_session_factory
from app.core.logging import configure_json_logging
from app.workers.handlers import handle_quality_run_failed
from app.workers.processor import process_one

logger = logging.getLogger(__name__)


def main() -> int:
    """Poll pending events until interrupted, or process one with ``--once``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="process at most one event")
    args = parser.parse_args()
    configure_json_logging(os.getenv("LOG_LEVEL", "INFO"))
    factory = get_session_factory()
    notifier = notifier_from_environment()

    def handler(message):
        handle_quality_run_failed(message, factory, notifier)

    poll_seconds = float(os.getenv("WORKER_POLL_SECONDS", "1"))
    lease_seconds = float(os.getenv("WORKER_LEASE_SECONDS", "60"))
    base_delay_seconds = float(os.getenv("WORKER_RETRY_BASE_SECONDS", "1"))

    while True:
        result = process_one(
            factory,
            handler,
            lease_seconds=lease_seconds,
            base_delay_seconds=base_delay_seconds,
        )
        logger.info("worker iteration: %s", result)
        if args.once:
            return 0
        if result == "EMPTY":
            time.sleep(poll_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
