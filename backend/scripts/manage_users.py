"""
User administration for the SQLite user store (USER_DB_PATH).

    python scripts/manage_users.py migrate                 # create / upgrade the schema
    python scripts/manage_users.py list
    python scripts/manage_users.py create-admin NAME       # prompts for the password
    python scripts/manage_users.py set-password NAME       # prompts; use to rotate a password
    python scripts/manage_users.py disable NAME | enable NAME
    python scripts/manage_users.py import-legacy PATH      # one-time import of a users.json

In Docker:
    docker compose exec backend python scripts/manage_users.py list

Passwords are read with getpass (never from argv, so they do not land in shell
history) or from the GRAPHIQ_NEW_PASSWORD environment variable for automation.
Nothing secret is printed.
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Settings  # noqa: E402
from database import UserRepository  # noqa: E402
from models.requests import check_password  # noqa: E402
from services.auth_service import hash_password  # noqa: E402


def _password(username: str, admin: bool) -> str:
    pw = os.environ.get("GRAPHIQ_NEW_PASSWORD")
    if pw is None:
        pw = getpass.getpass(f"New password for {username}: ")
        if getpass.getpass("Repeat: ") != pw:
            sys.exit("Passwords do not match.")
    try:
        check_password(pw, username)
    except ValueError as exc:
        sys.exit(f"Rejected: {exc}")
    if admin and len(pw) < 12:
        sys.exit("Rejected: administrator passwords need at least 12 characters.")
    return pw


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    sub.add_parser("list")
    for name in ("create-admin", "set-password", "disable", "enable"):
        sub.add_parser(name).add_argument("username")
    sub.add_parser("import-legacy").add_argument("path")
    args = p.parse_args(argv)

    settings = Settings.from_env()  # only USER_DB_PATH is needed; no secret required here
    repo = UserRepository(settings.user_db_path)
    repo.initialise()

    if args.cmd == "migrate":
        print(f"Schema version {repo.schema_version()} at {settings.user_db_path}")
    elif args.cmd == "list":
        for u in repo.list_users():
            flag = " (disabled)" if u["disabled"] else ""
            print(f"{u['username']:<24} {u['role']:<6} {u['email'] or '-':<32} {u['created_at']}{flag}")
    elif args.cmd == "create-admin":
        pw = _password(args.username, admin=True)
        repo.upsert_admin(args.username, hash_password(pw))
        print(f"Administrator {args.username!r} saved.")
    elif args.cmd == "set-password":
        if not repo.get_user(args.username):
            sys.exit(f"No user named {args.username!r}.")
        user = repo.get_user(args.username)
        pw = _password(args.username, admin=user["role"] == "admin")
        repo.set_password(args.username, hash_password(pw))
        print(f"Password for {args.username!r} changed. Existing tokens stay valid until they expire.")
    elif args.cmd in ("disable", "enable"):
        if not repo.set_disabled(args.username, args.cmd == "disable"):
            sys.exit(f"No user named {args.username!r}.")
        print(f"{args.username!r} {args.cmd}d.")
    elif args.cmd == "import-legacy":
        n = repo.migrate_legacy_users(args.path)
        print(f"Imported {n} users (existing usernames were kept; runs once per database).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
