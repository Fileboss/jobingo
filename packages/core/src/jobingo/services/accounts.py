"""Accounts, passwords and sessions.

Accounts are created and passwords set from the command line only (`jobingo.cli`):
there is no sign-up and no reset by mail. A session is a random token in a cookie,
of which the database keeps only the SHA-256.
"""

import hashlib
import logging
import re
import secrets
import threading
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from jobingo.db import Conn
from jobingo.domain.users import Preferences, User
from jobingo.logs import event

log = logging.getLogger(__name__)

SESSION_LIFETIME = timedelta(days=30)
MIN_PASSWORD_LENGTH = 12
# Past this many failures within the window, logins wait: for one name from one
# address, for one address under any name, and for one name from anywhere. The last is
# high, so that guessing from elsewhere rarely locks the name's owner out.
MAX_FAILURES = 5
MAX_CLIENT_FAILURES = 20
MAX_NAME_FAILURES = 50
FAILURE_WINDOW = timedelta(minutes=15)

_USERNAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,39}")
_hasher = PasswordHasher()
# Each check takes 64 MiB: a burst of logins waits its turn instead of filling the memory.
_checks = threading.BoundedSemaphore(4)
# Verified when the name is unknown, so that an answer takes as long either way.
_UNKNOWN_HASH = _hasher.hash(secrets.token_urlsafe(16))


class AccountError(ValueError):
    """A command-line request refused, with a message for the person typing it."""


class TooManyAttemptsError(Exception):
    """Too many failed logins for this name or from this address: it must wait."""


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UTC)


def normalize_username(username: str) -> str:
    return username.strip().lower()


def get_account(conn: Conn, username: str) -> User | None:
    row = conn.execute(
        "SELECT id, username FROM users WHERE username = %s",
        (username,),
    ).fetchone()
    return None if row is None else User.model_validate(row)


def list_accounts(conn: Conn) -> list[User]:
    rows = conn.execute("SELECT id, username FROM users ORDER BY id").fetchall()
    return [User.model_validate(row) for row in rows]


def ensure_account(conn: Conn, username: str) -> User:
    """An account with no password, for tests and evals: it cannot log in."""
    conn.execute(
        "INSERT INTO users (username) VALUES (%s) ON CONFLICT (username) DO NOTHING",
        (username,),
    )
    account = get_account(conn, username)
    assert account is not None
    return account


def _check_password(username: str, password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AccountError(f"the password needs at least {MIN_PASSWORD_LENGTH} characters")
    own = password.lower()
    if len(username) >= 3:
        own = own.replace(username, "")
    if len(own) < MIN_PASSWORD_LENGTH or len(set(own)) < 6 or own.isdigit():
        raise AccountError(
            "the password is too easy to guess: use several words, or one made by a password"
            " manager (the username in it does not count, and digits alone are refused)"
        )


def create_account(conn: Conn, username: str, password: str) -> User:
    username = normalize_username(username)
    if not _USERNAME.fullmatch(username):
        raise AccountError(
            "a username is 1 to 40 lowercase letters, digits, dots, dashes or underscores"
        )
    _check_password(username, password)
    row = conn.execute(
        "INSERT INTO users (username, password_hash) VALUES (%s, %s)"
        " ON CONFLICT (username) DO NOTHING RETURNING id, username",
        (username, _hasher.hash(password)),
    ).fetchone()
    if row is None:
        raise AccountError(f"the account {username} already exists")
    event(log, "account.created", user_id=row["id"])
    return User.model_validate(row)


def set_password(conn: Conn, username: str, password: str) -> User:
    """Also closes the account's sessions: a new password logs everyone out."""
    username = normalize_username(username)
    _check_password(username, password)
    with conn.transaction():
        row = conn.execute(
            "UPDATE users SET password_hash = %s WHERE username = %s RETURNING id, username",
            (_hasher.hash(password), username),
        ).fetchone()
        if row is None:
            raise AccountError(f"no account is named {username}")
        conn.execute("DELETE FROM sessions WHERE user_id = %s", (row["id"],))
    event(log, "account.password_set", user_id=row["id"])
    return User.model_validate(row)


def _verify(password_hash: str | None, password: str) -> bool:
    """With no hash (unknown name, or no password set yet), checks a dummy and fails."""
    try:
        _hasher.verify(password_hash or _UNKNOWN_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def authenticate(
    conn: Conn, username: str, password: str, client: str = "", now: datetime | None = None
) -> User | None:
    """The account if the password is right, None otherwise.

    `client` is the address the attempt came from. Raises `TooManyAttemptsError` once
    the name or the address has failed too often, before any check, so that guessing
    gets nothing more out of it.
    """
    username = normalize_username(username)
    if not _USERNAME.fullmatch(username):
        username = ""  # no account can have it, and what was typed is not kept
    with _checks:
        return _authenticate(conn, username, password, client, _now(now))


def _authenticate(
    conn: Conn, username: str, password: str, client: str, now: datetime
) -> User | None:
    failures = conn.execute(
        """
        SELECT count(*) FILTER (WHERE username = %(username)s AND client = %(client)s) AS pair,
               count(*) FILTER (WHERE client = %(client)s) AS client,
               count(*) FILTER (WHERE username = %(username)s) AS name
        FROM login_failures
        WHERE (username = %(username)s OR client = %(client)s) AND failed_at > %(since)s
        """,
        {"username": username, "client": client, "since": now - FAILURE_WINDOW},
    ).fetchone()
    row = conn.execute(
        "SELECT id, username, password_hash FROM users WHERE username = %s", (username,)
    ).fetchone()
    user_id = None if row is None else row["id"]
    if failures is not None and (
        failures["pair"] >= MAX_FAILURES
        or failures["client"] >= MAX_CLIENT_FAILURES
        or failures["name"] >= MAX_NAME_FAILURES
    ):
        event(log, "auth.login_throttled", logging.WARNING, user_id=user_id)
        raise TooManyAttemptsError

    if not _verify(None if row is None else row["password_hash"], password):
        conn.execute(
            "INSERT INTO login_failures (username, client, failed_at) VALUES (%s, %s, %s)",
            (username, client, now),
        )
        if row is None:
            reason = "unknown_account"
        elif row["password_hash"] is None:
            reason = "no_password"
        else:
            reason = "wrong_password"
        event(log, "auth.login_failed", logging.WARNING, user_id=user_id, reason=reason)
        return None

    assert row is not None  # with no account, `_verify` has failed
    with conn.transaction():
        conn.execute(
            "DELETE FROM login_failures WHERE username = %s AND client = %s", (username, client)
        )
        if _hasher.check_needs_rehash(row["password_hash"]):
            conn.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (_hasher.hash(password), row["id"]),
            )
    event(log, "auth.login", user_id=row["id"])
    return User(id=row["id"], username=row["username"])


def _token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def open_session(conn: Conn, user_id: int, now: datetime | None = None) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
        (_token_hash(token), user_id, _now(now) + SESSION_LIFETIME),
    )
    return token


def session_user(conn: Conn, token: str, now: datetime | None = None) -> User | None:
    row = conn.execute(
        "SELECT u.id, u.username FROM sessions s JOIN users u ON u.id = s.user_id"
        " WHERE s.token_hash = %s AND s.expires_at > %s",
        (_token_hash(token), _now(now)),
    ).fetchone()
    return None if row is None else User.model_validate(row)


def close_session(conn: Conn, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = %s", (_token_hash(token),))


def purge_expired(conn: Conn, now: datetime | None = None) -> None:
    """Expired sessions and failures too old to count."""
    now = _now(now)
    with conn.transaction():
        conn.execute("DELETE FROM sessions WHERE expires_at <= %s", (now,))
        conn.execute("DELETE FROM login_failures WHERE failed_at <= %s", (now - FAILURE_WINDOW,))


def load_preferences(conn: Conn, user_id: int) -> Preferences:
    row = conn.execute("SELECT cv_preview FROM users WHERE id = %s", (user_id,)).fetchone()
    return Preferences.model_validate(row)


def save_preferences(conn: Conn, user_id: int, preferences: Preferences) -> None:
    conn.execute(
        "UPDATE users SET cv_preview = %s WHERE id = %s", (preferences.cv_preview, user_id)
    )
