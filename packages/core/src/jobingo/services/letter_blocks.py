"""The user's letter blocks: named paragraphs they wrote, which the workshop copies into a
letter. The model reads them, for the tone when it drafts a letter, so they hold no contact
details."""

import logging
from datetime import datetime
from typing import Annotated

from psycopg import errors
from pydantic import BaseModel, Field, StringConstraints

from jobingo.db import Conn
from jobingo.domain.personal_data import find_personal_data
from jobingo.logs import event

log = logging.getLogger(__name__)

MAX_BLOCKS = 100
MAX_CHARS = 8000

_KINDS = {"email": "une adresse e-mail", "phone": "un numéro de téléphone", "url": "un lien"}
_COLUMNS = "id, name, text, updated_at"


class LetterBlock(BaseModel):
    id: int
    name: str
    text: str
    updated_at: datetime


class LetterBlockBody(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_CHARS)
    ]


class BlockOrder(BaseModel):
    ids: list[int] = Field(max_length=MAX_BLOCKS)


class BlockRefusedError(Exception):
    """The block cannot be kept as it is. The message is shown to the user."""


def list_blocks(conn: Conn, user_id: int) -> list[LetterBlock]:
    """In the user's order."""
    rows = conn.execute(
        f"SELECT {_COLUMNS} FROM letter_blocks WHERE user_id = %s ORDER BY position, id",  # nosec B608
        (user_id,),
    )
    return [LetterBlock.model_validate(row) for row in rows]


def _check(body: LetterBlockBody) -> None:
    findings = find_personal_data(f"{body.name}\n{body.text}")
    if findings:
        found = _KINDS.get(findings[0].kind, "une coordonnée")
        raise BlockRefusedError(
            f"Ce bloc contient {found} : « {findings[0].snippet} ». Retirez-la : le modèle lit "
            "vos blocs, et vos coordonnées sont ajoutées à la lettre par le code."
        )


def _taken(name: str) -> BlockRefusedError:
    return BlockRefusedError(f"Un autre bloc s'appelle déjà « {name} ». Choisissez un autre nom.")


def create_block(conn: Conn, user_id: int, body: LetterBlockBody) -> LetterBlock:
    """Added after the others. Raises `BlockRefusedError`."""
    _check(body)
    if len(list_blocks(conn, user_id)) >= MAX_BLOCKS:
        raise BlockRefusedError(f"Vous avez déjà {MAX_BLOCKS} blocs : supprimez-en un d'abord.")
    try:
        row = conn.execute(
            f"""
            INSERT INTO letter_blocks (user_id, name, text, position)
            SELECT %s, %s, %s, COALESCE(MAX(position), 0) + 1 FROM letter_blocks
            WHERE user_id = %s RETURNING {_COLUMNS}
            """,  # nosec B608
            (user_id, body.name, body.text, user_id),
        ).fetchone()
    except errors.UniqueViolation:
        raise _taken(body.name) from None
    block = LetterBlock.model_validate(row)
    event(log, "letter_block.created", user_id=user_id, block_id=block.id, chars=len(block.text))
    return block


def update_block(
    conn: Conn, user_id: int, block_id: int, body: LetterBlockBody
) -> LetterBlock | None:
    """Letters already made from it do not change. None: no such block. Raises
    `BlockRefusedError`."""
    _check(body)
    try:
        row = conn.execute(
            f"UPDATE letter_blocks SET name = %s, text = %s, updated_at = now()"  # nosec B608
            f" WHERE user_id = %s AND id = %s RETURNING {_COLUMNS}",
            (body.name, body.text, user_id, block_id),
        ).fetchone()
    except errors.UniqueViolation:
        raise _taken(body.name) from None
    return LetterBlock.model_validate(row) if row else None


def order_blocks(conn: Conn, user_id: int, ids: list[int]) -> list[LetterBlock]:
    """The blocks in the order of `ids`; one it does not name goes after, as it was."""
    known = [block.id for block in list_blocks(conn, user_id)]
    ordered = [block_id for block_id in dict.fromkeys(ids) if block_id in known]
    ordered += [block_id for block_id in known if block_id not in ordered]
    with conn.transaction():
        for position, block_id in enumerate(ordered, start=1):
            conn.execute(
                "UPDATE letter_blocks SET position = %s WHERE user_id = %s AND id = %s",
                (position, user_id, block_id),
            )
    return list_blocks(conn, user_id)


def delete_block(conn: Conn, user_id: int, block_id: int) -> bool:
    deleted = conn.execute(
        "DELETE FROM letter_blocks WHERE user_id = %s AND id = %s", (user_id, block_id)
    ).rowcount
    if deleted:
        event(log, "letter_block.deleted", user_id=user_id, block_id=block_id)
    return bool(deleted)


def tone_reference(conn: Conn, user_id: int) -> str:
    """The blocks as one text, as many as `draft_letter` was measured to read."""
    kept: list[str] = []
    size = 0
    for block in list_blocks(conn, user_id):
        size += len(block.text) + 2
        if size > MAX_CHARS + 2:
            break
        kept.append(block.text)
    return "\n\n".join(kept)
