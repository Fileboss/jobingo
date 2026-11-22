"""The identity and the photo, in their own table, apart from the CV."""

from collections.abc import Sequence

from jobingo.db import Conn
from jobingo.domain.identity import Identity
from jobingo.services.photo import decode_upload


def load_identity(conn: Conn, user_id: int) -> Identity:
    row = conn.execute(
        """
        SELECT name, email, phone, address, website, linkedin, github
        FROM identities
        WHERE user_id = %s
        """,
        (user_id,),
    ).fetchone()
    return Identity.model_validate(row) if row else Identity()


# Shorter parts of a name or handle (« Le », « de ») would redact ordinary words.
_MIN_PART = 3


def redaction_values(conn: Conn, user_id: int, mailbox: Sequence[str] = ()) -> list[str]:
    """The values to replace with `[CANDIDAT]` in everything sent to the model: the
    name and each of its parts, the contact details, the profile handles as the CV
    prints them, and `mailbox`, the addresses the app reads and sends mail from.

    `llm` cannot import identity, so redaction is decided here, above it, and handed
    down as opaque strings that `llm.journal.run_task` requires.
    """
    identity = load_identity(conn, user_id)
    parts = [part for part in identity.name.split() if len(part) >= _MIN_PART]
    links = [
        entry.text
        for entry in identity.contact_entries()
        if entry.kind in ("website", "linkedin", "github") and len(entry.text) >= _MIN_PART
    ]
    values = [identity.name, *parts, identity.email, identity.phone, identity.address]
    return [value for value in (*values, *links, *mailbox) if value]


def save_identity(conn: Conn, user_id: int, identity: Identity) -> None:
    conn.execute(
        """
        INSERT INTO identities (user_id, name, email, phone, address, website, linkedin, github)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (user_id) DO UPDATE SET
            name = EXCLUDED.name,
            email = EXCLUDED.email,
            phone = EXCLUDED.phone,
            address = EXCLUDED.address,
            website = EXCLUDED.website,
            linkedin = EXCLUDED.linkedin,
            github = EXCLUDED.github,
            updated_at = now()
        """,
        (
            user_id,
            identity.name,
            identity.email,
            identity.phone,
            identity.address,
            identity.website,
            identity.linkedin,
            identity.github,
        ),
    )


def has_photo(conn: Conn, user_id: int) -> bool:
    row = conn.execute(
        "SELECT photo IS NOT NULL AS present FROM identities WHERE user_id = %s", (user_id,)
    ).fetchone()
    return row is not None and row["present"]


def load_photo(conn: Conn, user_id: int) -> bytes | None:
    row = conn.execute("SELECT photo FROM identities WHERE user_id = %s", (user_id,)).fetchone()
    return row["photo"] if row else None


def save_photo(conn: Conn, user_id: int, data_base64: str) -> None:
    """Raises `InvalidPhotoError`, with the message for the user."""
    photo = decode_upload(data_base64)
    conn.execute(
        """
        INSERT INTO identities (user_id, photo) VALUES (%s, %s)
        ON CONFLICT (user_id) DO UPDATE SET photo = EXCLUDED.photo, updated_at = now()
        """,
        (user_id, photo),
    )


def remove_photo(conn: Conn, user_id: int) -> None:
    conn.execute(
        "UPDATE identities SET photo = NULL, updated_at = now() WHERE user_id = %s", (user_id,)
    )
