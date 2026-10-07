"""Interactively create the first or an additional Admin account."""

import argparse
from getpass import getpass

from app.auth import hash_password
from app.core.database import get_session_factory
from app.models import UserRecord
from sqlalchemy import select


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username")
    parser.add_argument("--role", choices=("Admin", "Engineer", "Viewer"), default="Admin")
    args = parser.parse_args()
    password = getpass("Admin password (12+ characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        parser.error("passwords do not match")

    factory = get_session_factory()
    with factory.begin() as session:
        if session.scalar(select(UserRecord).where(UserRecord.username == args.username)):
            parser.error("username already exists")
        session.add(
            UserRecord(
                username=args.username,
                password_hash=hash_password(password),
                role=args.role,
            )
        )
    print(f"Created {args.role} user {args.username!r}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
