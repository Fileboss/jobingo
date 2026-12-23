"""Login, sessions and the accounts behind them."""

import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from tests.accounts import TEST_PASSWORD, TEST_USERNAME

from jobingo import cli
from jobingo.config import Settings
from jobingo.db import Conn
from jobingo.services import accounts
from jobingo_api.deps import SESSION_COOKIE
from jobingo_api.main import create_app


@pytest.fixture
def anonymous(settings: Settings, conn: Conn):
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as test_client:
        yield test_client


def _log_in(client: TestClient, username: str = TEST_USERNAME, password: str = TEST_PASSWORD):
    return client.post("/api/session", json={"username": username, "password": password})


def test_every_route_but_health_and_login_needs_a_session(anonymous: TestClient):
    """Asked for real, so that a route added without the dependency is caught too."""
    open_routes: list[str] = []
    for path, methods in create_app().openapi()["paths"].items():
        url = re.sub(r"\{lang\}", "fr", path)
        url = re.sub(r"\{[a-z_]+\}", "1", url)
        for method in methods:
            if anonymous.request(method.upper(), url, json={}).status_code != 401:
                open_routes.append(f"{method.upper()} {path}")
    assert sorted(open_routes) == ["DELETE /api/session", "GET /api/health", "POST /api/session"]


def test_a_login_opens_a_session_in_a_protected_cookie(anonymous: TestClient, conn: Conn):
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)

    response = _log_in(anonymous, username="  Test-Account ")

    assert response.status_code == 200
    assert response.json()["username"] == TEST_USERNAME
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Max-Age=2592000" in cookie
    assert anonymous.get("/api/me").json()["username"] == TEST_USERNAME


def test_the_cookie_is_secure_by_default(settings: Settings, conn: Conn):
    assert Settings.model_fields["session_cookie_secure"].default is True
    secure = settings.model_copy(update={"session_cookie_secure": True})
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)
    with TestClient(create_app(secure), base_url="http://127.0.0.1") as client:
        assert "Secure" in _log_in(client).headers["set-cookie"]


def test_a_wrong_password_and_an_unknown_name_get_the_same_answer(
    anonymous: TestClient, conn: Conn
):
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)

    wrong = _log_in(anonymous, password="not the password")
    unknown = _log_in(anonymous, username="nobody")

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"message": "Identifiant ou mot de passe incorrect."}
    assert "set-cookie" not in wrong.headers
    assert anonymous.get("/api/me").status_code == 401


def test_an_account_without_a_password_cannot_log_in(anonymous: TestClient, conn: Conn):
    accounts.ensure_account(conn, "no-password")
    assert _log_in(anonymous, username="no-password", password="").status_code == 401


def test_logging_out_closes_the_session(client: TestClient):
    cookies = dict(client.cookies)

    assert client.delete("/api/session").status_code == 204
    assert client.get("/api/me").status_code == 401
    client.cookies = cookies  # a copy of the old cookie opens nothing either
    assert client.get("/api/me").status_code == 401
    assert client.delete("/api/session").status_code == 204


def test_only_the_tokens_hash_is_stored(client: TestClient, conn: Conn):
    token = client.cookies[SESSION_COOKIE]
    [row] = conn.execute("SELECT token_hash FROM sessions").fetchall()
    assert token.encode() not in bytes(row["token_hash"])
    assert len(row["token_hash"]) == 32


def test_a_new_password_closes_the_accounts_sessions(client: TestClient, conn: Conn):
    accounts.set_password(conn, TEST_USERNAME, "another fictional password")
    assert client.get("/api/me").status_code == 401


def test_a_session_expires(conn: Conn):
    user = accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)
    now = datetime(2026, 11, 22, tzinfo=UTC)
    token = accounts.open_session(conn, user.id, now=now)

    assert accounts.session_user(conn, token, now=now + timedelta(days=29)) == user
    assert accounts.session_user(conn, token, now=now + timedelta(days=30)) is None
    accounts.purge_expired(conn, now=now + timedelta(days=30))
    assert conn.execute("SELECT count(*) AS n FROM sessions").fetchone() == {"n": 0}


def test_a_burst_of_failed_logins_does_not_block_the_app(client: TestClient):
    """Each failure held a connection while its event waited for another of the same pool:
    a dozen at once blocked every request for 30 seconds."""

    def fail(n: int) -> int:
        return _log_in(client, f"name-{n}", "wrong").status_code

    started = time.monotonic()
    with ThreadPoolExecutor(30) as threads:
        answers = threads.map(fail, range(30))
        assert client.get("/api/me").status_code == 200
        assert set(answers) <= {401, 429}
    assert time.monotonic() - started < 15


def test_the_server_purges_while_it_runs(
    settings: Settings, conn: Conn, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("jobingo_api.main.PURGE_EVERY_S", 0.05)
    with TestClient(create_app(settings), base_url="http://127.0.0.1"):
        time.sleep(0.2)
        conn.execute(
            "INSERT INTO login_failures (username, failed_at)"
            " VALUES ('typed', now() - interval '1 hour')"
        )
        deadline = time.monotonic() + 5
        while conn.execute("SELECT 1 FROM login_failures").fetchone():
            assert time.monotonic() < deadline
            time.sleep(0.05)


def test_a_new_login_replaces_the_browsers_session(client: TestClient, conn: Conn):
    assert _log_in(client).status_code == 200
    assert conn.execute("SELECT count(*) AS n FROM sessions").fetchone() == {"n": 1}
    assert client.get("/api/me").status_code == 200


def test_a_name_no_account_can_have_is_refused_and_not_kept(anonymous: TestClient, conn: Conn):
    assert _log_in(anonymous, username="a\x00 b").status_code == 401
    assert conn.execute("SELECT username FROM login_failures").fetchall() == [{"username": ""}]


def test_repeated_failures_make_a_name_wait(conn: Conn):
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)
    now = datetime(2026, 11, 22, tzinfo=UTC)
    for _ in range(accounts.MAX_FAILURES):
        assert accounts.authenticate(conn, TEST_USERNAME, "wrong", now=now) is None

    with pytest.raises(accounts.TooManyAttemptsError):
        accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD, now=now)
    later = now + accounts.FAILURE_WINDOW + timedelta(seconds=1)
    assert accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD, now=later) is not None


def test_guessing_from_elsewhere_does_not_lock_the_owner_out(conn: Conn):
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)
    for _ in range(accounts.MAX_FAILURES):
        accounts.authenticate(conn, TEST_USERNAME, "wrong", client="203.0.113.9")

    with pytest.raises(accounts.TooManyAttemptsError):
        accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD, client="203.0.113.9")
    assert accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD, client="198.51.100.4")


def test_one_address_guessing_many_names_waits(conn: Conn):
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)
    for n in range(accounts.MAX_CLIENT_FAILURES):
        accounts.authenticate(conn, f"name-{n}", "wrong", client="203.0.113.9")

    with pytest.raises(accounts.TooManyAttemptsError):
        accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD, client="203.0.113.9")


def test_a_name_guessed_from_everywhere_waits(conn: Conn):
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)
    for n in range(accounts.MAX_NAME_FAILURES):
        accounts.authenticate(conn, TEST_USERNAME, "wrong", client=f"203.0.113.{n}")

    with pytest.raises(accounts.TooManyAttemptsError):
        accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD, client="198.51.100.4")


def test_the_route_counts_failures_by_the_client_address(anonymous: TestClient, conn: Conn):
    _log_in(anonymous, username="nobody", password="wrong")
    row = conn.execute("SELECT client FROM login_failures").fetchone()
    assert row is not None and row["client"] == "testclient"


def test_an_unknown_name_is_throttled_like_a_known_one(anonymous: TestClient):
    for _ in range(accounts.MAX_FAILURES):
        _log_in(anonymous, username="nobody")
    response = _log_in(anonymous, username="nobody")
    assert response.status_code == 429
    assert "quart d’heure" in response.json()["message"]


def test_a_success_clears_the_failures(conn: Conn):
    accounts.create_account(conn, TEST_USERNAME, TEST_PASSWORD)
    for _ in range(accounts.MAX_FAILURES - 1):
        accounts.authenticate(conn, TEST_USERNAME, "wrong")
    accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD)
    assert accounts.authenticate(conn, TEST_USERNAME, "wrong") is None
    assert accounts.authenticate(conn, TEST_USERNAME, TEST_PASSWORD) is not None


def test_a_login_event_names_no_password(client: TestClient, conn: Conn):
    rows = conn.execute("SELECT name, fields::text AS fields FROM app_events").fetchall()
    assert {row["name"] for row in rows} >= {"account.created", "auth.login"}
    assert all(TEST_PASSWORD not in row["fields"] for row in rows)


@pytest.mark.parametrize(
    ("username", "password", "refusal"),
    [
        ("alex", "short", "at least 12"),
        ("alex", "Alex12345678", "easy to guess"),
        ("alex", "aaaaaaaaaaaaaaaa", "easy to guess"),
        ("alex", "202612232026", "easy to guess"),
        ("Alex Moreau", TEST_PASSWORD, "lowercase"),
        ("", TEST_PASSWORD, "lowercase"),
    ],
)
def test_an_account_needs_a_valid_name_and_a_long_password(
    conn: Conn, username: str, password: str, refusal: str
):
    with pytest.raises(accounts.AccountError, match=refusal):
        accounts.create_account(conn, username, password)


def test_an_account_is_created_once(conn: Conn):
    created = accounts.create_account(conn, "alex", TEST_PASSWORD)
    with pytest.raises(accounts.AccountError, match="already exists"):
        accounts.create_account(conn, "ALEX", TEST_PASSWORD)
    assert accounts.ensure_account(conn, "alex") == accounts.ensure_account(conn, "alex")
    assert accounts.ensure_account(conn, "alex").id == created.id
    assert accounts.ensure_account(conn, "sam").id != created.id
    assert accounts.get_account(conn, "nobody") is None


def test_the_command_line_creates_lists_and_resets(
    conn: Conn,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{TEST_PASSWORD}\n"))
    assert cli.main(["account", "create", "alex"], settings) == 0
    monkeypatch.setattr("sys.stdin", io.StringIO("a newer fictional password\n"))
    assert cli.main(["account", "password", "alex"], settings) == 0
    assert cli.main(["account", "list"], settings) == 0

    out = capsys.readouterr().out
    assert "account alex created" in out and out.strip().endswith("alex")
    assert accounts.authenticate(conn, "alex", "a newer fictional password") is not None


def test_the_command_line_refuses_an_unknown_account(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{TEST_PASSWORD}\n"))
    assert cli.main(["account", "password", "nobody"], settings) == 1
    assert "refused: no account is named nobody" in capsys.readouterr().err
