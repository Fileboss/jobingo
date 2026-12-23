"""Migration 0026 carries the former weights and scores forward: development data is
kept, and a score computed before still explains itself."""

from collections.abc import Generator, Iterator
from contextlib import contextmanager
from uuid import uuid4

import psycopg
import pytest
from psycopg.conninfo import make_conninfo
from psycopg.sql import SQL, Identifier
from psycopg.types.json import Jsonb
from tests.conftest import SERVER_URL

from jobingo.db import Conn, _migration_files, connect, migrate  # pyright: ignore[reportPrivateUsage]
from jobingo.services.accounts import ensure_account
from jobingo.services.objectives import load_objectives

CRITERIA_MIGRATION = "0026_scoring_criteria.sql"


@contextmanager
def database_before(migration: str) -> Generator[Conn]:
    """A new database with every migration before `migration`."""
    name = f"jobingo_migration_{uuid4().hex}"
    with psycopg.connect(SERVER_URL, autocommit=True) as admin:
        admin.execute(SQL("CREATE DATABASE {}").format(Identifier(name)))
        try:
            with connect(make_conninfo(SERVER_URL, dbname=name)) as conn:
                earlier = [(n, sql) for n, sql in _migration_files() if n < migration]
                migrate(conn, earlier)
                yield conn
        finally:
            admin.execute(SQL("DROP DATABASE {} WITH (FORCE)").format(Identifier(name)))


@pytest.fixture
def before() -> Iterator[Conn]:
    with database_before(CRITERIA_MIGRATION) as conn:
        yield conn


def test_the_former_weights_and_ratings_become_criteria(before: Conn):
    user = ensure_account(before, "alex").id
    before.execute(
        "INSERT INTO objectives (user_id, hard_filters, weights, preferences)"
        " VALUES (%s, '{}', %s, 'Des API.')",
        (user, Jsonb({"mission": 2, "stack": 0.5, "salary": 4, "culture": 1})),
    )
    offer = before.execute(
        "INSERT INTO offers (user_id, title, company_name, contract, remote, description_md,"
        " dedup_key) VALUES (%s, 'Data engineer', 'Plume', '', '', '', 'k') RETURNING id",
        (user,),
    ).fetchone()
    assert offer is not None
    for criteria in ({"mission": 8, "stack": 9, "salary": 6, "culture": 7}, None):
        before.execute(
            "INSERT INTO offer_scores (user_id, offer_id, passed_filters, eliminated_by,"
            " unknown, criteria, fit_score, salary_score, summary, strengths, gaps, weights,"
            " objectives_hash, cv_version) VALUES (%s, %s, %s, '[]', '[]', %s, 82, 60, '',"
            " '[]', '[]', %s, 'h', 1)",
            (
                user,
                offer["id"],
                criteria is not None,
                Jsonb(criteria) if criteria else None,
                Jsonb({"mission": 2, "stack": 2, "culture": 1}),
            ),
        )

    assert migrate(before) == [name for name, _ in _migration_files() if name >= CRITERIA_MIGRATION]

    objectives, _ = load_objectives(before, user)
    assert [(c.label, c.weight) for c in objectives.criteria] == [
        ("Mission", 2),
        ("Stack technique", 0.5),
        ("Culture", 1),
    ]
    assert objectives.preferences == "Des API."
    rated, filtered = before.execute(
        "SELECT criteria, salary_rating FROM offer_scores ORDER BY id"
    ).fetchall()
    assert rated["criteria"] == [
        {"label": "Mission", "weight": 2, "rating": 8},
        {"label": "Stack technique", "weight": 2, "rating": 9},
        {"label": "Culture", "weight": 1, "rating": 7},
    ]
    assert rated["salary_rating"] == 6
    assert filtered["criteria"] is None and filtered["salary_rating"] is None
