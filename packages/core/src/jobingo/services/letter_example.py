"""The user's reference letter: a cover letter they wrote before, which the model reads
for its tone and form when it drafts a new one. It is never a source of facts: the
letter's checks refuse a fact or a passage taken from it."""

import logging
from datetime import datetime

from pydantic import BaseModel, Field

from jobingo.db import Conn
from jobingo.domain.personal_data import find_personal_data
from jobingo.logs import event

log = logging.getLogger(__name__)

MAX_CHARS = 8000

_KINDS = {"email": "une adresse e-mail", "phone": "un numéro de téléphone", "url": "un lien"}


class LetterExample(BaseModel):
    text: str
    updated_at: datetime | None


class LetterExampleBody(BaseModel):
    text: str = Field(max_length=MAX_CHARS)


class LetterExampleRefusedError(Exception):
    """The text holds contact details. The message is shown to the user."""


def load_letter_example(conn: Conn, user_id: int) -> LetterExample:
    row = conn.execute(
        "SELECT text, updated_at FROM letter_examples WHERE user_id = %s", (user_id,)
    ).fetchone()
    return LetterExample.model_validate(row) if row else LetterExample(text="", updated_at=None)


def save_letter_example(conn: Conn, user_id: int, text: str) -> LetterExample:
    """An empty text removes the example. Raises `LetterExampleRefusedError` when the
    text holds contact details: the model reads it, and they belong to the identity."""
    text = text.strip()
    if not text:
        conn.execute("DELETE FROM letter_examples WHERE user_id = %s", (user_id,))
        event(log, "letter_example.removed", user_id=user_id)
        return LetterExample(text="", updated_at=None)
    findings = find_personal_data(text)
    if findings:
        first = findings[0]
        raise LetterExampleRefusedError(
            f"Ligne {first.line_no} : {_KINDS.get(first.kind, 'une coordonnée')}. Collez "
            "seulement le corps de la lettre, sans en-tête ni signature : le modèle lit ce "
            "texte, et vos coordonnées sont ajoutées par le code."
        )
    conn.execute(
        """
        INSERT INTO letter_examples (user_id, text) VALUES (%s, %s)
        ON CONFLICT (user_id) DO UPDATE SET text = EXCLUDED.text, updated_at = now()
        """,
        (user_id, text),
    )
    event(log, "letter_example.saved", user_id=user_id, chars=len(text))
    return load_letter_example(conn, user_id)
