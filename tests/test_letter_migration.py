"""Migrations 0027 and 0028 carry the reference letter and the letters forward."""

from typing import Any

from psycopg.types.json import Jsonb
from tests.test_criteria_migration import database_before

from jobingo.db import migrate
from jobingo.services.accounts import ensure_account
from jobingo.services.letter_blocks import list_blocks
from jobingo.services.letters import get_letter


def test_the_reference_letter_becomes_a_block_and_slots_become_paragraphs():
    with database_before("0027_letter_blocks.sql") as conn:
        user = ensure_account(conn, "alex").id
        conn.execute(
            "INSERT INTO letter_examples (user_id, text) VALUES (%s, 'Madame, Monsieur.')", (user,)
        )
        application = conn.execute(
            "INSERT INTO applications (user_id, title, company_name)"
            " VALUES (%s, 'Data engineer', 'Plume') RETURNING id",
            (user,),
        ).fetchone()
        assert application is not None
        refused: dict[str, Any] = {
            "name": "motivation",
            "max_words": 100,
            "text": "",
            "proposed": "400 collectivités.",
            "rejected_reason": "chiffre absent des sources : 400",
            "unsourced_names": [],
        }
        letter = conn.execute(
            "INSERT INTO letters (user_id, application_id, template, recipient, proposal, texts)"
            " VALUES (%s, %s, 'lettre-classique', 'Plume', %s, %s) RETURNING id",
            (
                user,
                application["id"],
                Jsonb({"slots": [refused], "cited_ids": [], "warnings": []}),
                Jsonb({"adequation": "Deux.", "accroche": "Un."}),
            ),
        ).fetchone()
        assert letter is not None

        migrate(conn)

        assert [(b.name, b.text) for b in list_blocks(conn, user)] == [
            ("Lettre de référence", "Madame, Monsieur.")
        ]
        view = get_letter(conn, user, letter["id"])
        assert view is not None
        assert [(p.name, p.text) for p in view.paragraphs] == [
            ("Accroche", "Un."),
            ("Adéquation", "Deux."),
            ("Motivation", ""),
        ]
        assert view.paragraphs[2].proposed == "400 collectivités."
