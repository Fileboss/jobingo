"""Account administration, from the command line only: there is no sign-up in the app.

    python -m jobingo.cli account create <username>
    python -m jobingo.cli account password <username>
    python -m jobingo.cli account list

The password is never an argument, so it stays out of the shell history: it is asked
twice on a terminal, or read as one line from standard input otherwise.
"""

import argparse
import getpass
import sys

from jobingo.config import Settings
from jobingo.db import connect, migrate
from jobingo.services import accounts


def _read_password() -> str:
    if not sys.stdin.isatty():
        return sys.stdin.readline().rstrip("\n")
    password = getpass.getpass("Password: ")
    if getpass.getpass("Again: ") != password:
        raise accounts.AccountError("the two passwords differ")
    return password


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobingo.cli")
    commands = parser.add_subparsers(dest="group", required=True)
    account = commands.add_parser("account").add_subparsers(dest="action", required=True)
    account.add_parser("create", help="create an account and set its password").add_argument(
        "username"
    )
    account.add_parser("password", help="set an account's password").add_argument("username")
    account.add_parser("list", help="list the accounts")
    args = parser.parse_args(argv)

    with connect((settings or Settings()).database_url) as conn:
        migrate(conn)
        try:
            if args.action == "list":
                for user in accounts.list_accounts(conn):
                    print(user.username)
            elif args.action == "create":
                user = accounts.create_account(conn, args.username, _read_password())
                print(f"account {user.username} created")
            else:
                user = accounts.set_password(conn, args.username, _read_password())
                print(f"password of {user.username} set, its sessions closed")
        except accounts.AccountError as error:
            print(f"refused: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
