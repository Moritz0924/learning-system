"""Create the first application administrator in PostgreSQL after migrations."""

from __future__ import annotations

import argparse
import getpass
import sys

from backend.app.application.auth_service import AuthError, AuthService
from backend.app.core.security import auth_settings
from backend.app.db import SessionLocal, engine


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the first application administrator.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", default="Administrator")
    args = parser.parse_args()
    if engine.dialect.name != "postgresql":
        print("Bootstrap Admin requires PostgreSQL DATABASE_URL.", file=sys.stderr)
        return 2
    password = getpass.getpass("Admin password: ")
    if password != getpass.getpass("Confirm admin password: "):
        print("Passwords do not match.", file=sys.stderr)
        return 2
    try:
        with SessionLocal() as session:
            admin = AuthService(session, auth_settings()).bootstrap_admin(
                email=args.email, password=password, display_name=args.display_name
            )
    except AuthError as exc:
        print(f"Admin was not created: {exc}", file=sys.stderr)
        return 1
    print(f"Admin account ready: {admin.email} ({admin.id}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
