"""Create or drop a worktree's development database.

Usage: `dev_db.py create|drop <name>`. A new database gets the migrations and one
fictional account to log in with, `DEMO_USERNAME` and `DEMO_PASSWORD`, and no other data.
The main database, which holds the user's real data, is refused.
"""

import os
import sys

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.sql import SQL, Identifier

from jobingo.db import connect, migrate
from jobingo.services import accounts

SERVER_URL = os.environ.get(
    "POSTGRES_SERVER_URL", "postgresql://jobingo:jobingo@127.0.0.1:5433/postgres"
)
MAIN_DATABASE = "jobingo"
# Fictional, for agents and demos on a throwaway database only.
DEMO_USERNAME = "alex"
DEMO_PASSWORD = "alex-moreau-demo"


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("create", "drop"):
        print("usage: dev_db.py create|drop <name>", file=sys.stderr)
        return 2
    action, name = sys.argv[1:]
    if name == MAIN_DATABASE:
        print("refused: this is the main database", file=sys.stderr)
        return 1

    try:
        admin = psycopg.connect(SERVER_URL, autocommit=True)
    except psycopg.OperationalError as error:
        print(f"Postgres is unreachable, run `make db-up`: {error}", file=sys.stderr)
        return 1
    with admin:
        if action == "drop":
            admin.execute(SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(Identifier(name)))
            return 0
        try:
            admin.execute(SQL("CREATE DATABASE {}").format(Identifier(name)))
        except psycopg.errors.DuplicateDatabase:
            print(f"database {name} already exists, keeping it")
    with connect(make_conninfo(SERVER_URL, dbname=name)) as conn:
        migrate(conn)
        if accounts.get_account(conn, DEMO_USERNAME) is None:
            accounts.create_account(conn, DEMO_USERNAME, DEMO_PASSWORD)
    print(f"log in as {DEMO_USERNAME} / {DEMO_PASSWORD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
