"""OBSERVABILITY_USERS: which accounts see « Suivi de l'IA ». Unset, every account."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from tests.accounts import log_in_as

from jobingo.config import Settings
from jobingo.db import Conn
from jobingo_api.main import create_app

PREFIX = "/api/observability"


def _client(settings: Settings, users: list[str]) -> TestClient:
    app = create_app(settings.model_copy(update={"observability_users": users}))
    return TestClient(app, base_url="http://127.0.0.1")


@pytest.fixture
def clients(settings: Settings, conn: Conn) -> Iterator[tuple[TestClient, TestClient]]:
    # Opened first: the app's database pool starts with the client.
    with _client(settings, ["suivi-admin"]) as allowed, _client(settings, ["suivi-admin"]) as other:
        log_in_as(allowed, conn, "suivi-admin")
        log_in_as(other, conn, "suivi-guest")
        yield allowed, other


def test_the_setting_reads_names_separated_by_commas(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("OBSERVABILITY_USERS", " Alex , sam,,")
    assert Settings(_env_file=None).observability_users == ["alex", "sam"]  # type: ignore[call-arg]
    monkeypatch.setenv("OBSERVABILITY_USERS", "")
    assert Settings(_env_file=None).observability_users == []  # type: ignore[call-arg]
    monkeypatch.delenv("OBSERVABILITY_USERS")
    unset = Settings(_env_file=None)  # type: ignore[call-arg]
    assert unset.observability_users is None
    assert unset.sees_observability("anyone")


def test_every_account_sees_it_when_the_setting_is_unset(client: TestClient):
    assert client.get("/api/me").json()["observability"] is True
    assert client.get(f"{PREFIX}/usage").status_code == 200


def test_only_the_named_accounts_see_it(clients: tuple[TestClient, TestClient]):
    allowed, other = clients
    assert allowed.get("/api/me").json()["observability"] is True
    assert other.get("/api/me").json()["observability"] is False
    assert allowed.get(f"{PREFIX}/usage").status_code == 200

    paths = create_app().openapi()["paths"]
    refused: dict[str, int] = {}
    for path, methods in paths.items():
        if not path.startswith(PREFIX):
            continue
        url = path.replace("{call_id}", "1").replace("{task}", "score_offer")
        for method in methods:
            refused[f"{method} {path}"] = other.request(method, url).status_code
    assert refused
    assert set(refused.values()) == {403}, refused


def _a_call(conn: Conn, user_id: int, cost: str) -> int:
    row = conn.execute(
        """
        INSERT INTO llm_calls (user_id, task, prompt_version, model, status, input_hash,
            attempts, input_tokens, output_tokens, cache_read_tokens, cache_write_tokens,
            cost_usd, latency_ms)
        VALUES (%s, 'score_offer', 1, 'claude-haiku-5-5', 'ok', 'h', 1, 1, 1, 0, 0, %s, 1)
        RETURNING id
        """,
        (user_id, cost),
    ).fetchone()
    assert row is not None
    conn.execute(
        "INSERT INTO app_events (user_id, level, name, logger, fields, llm_call_id)"
        " VALUES (%s, 'INFO', 'test.call', 'jobingo.test', '{}', %s)",
        (user_id, row["id"]),
    )
    return row["id"]


def test_the_named_accounts_see_every_accounts_usage(
    clients: tuple[TestClient, TestClient], conn: Conn
):
    allowed, _ = clients
    admin = conn.execute("SELECT id FROM users WHERE username = 'suivi-admin'").fetchone()
    guest = conn.execute("SELECT id FROM users WHERE username = 'suivi-guest'").fetchone()
    assert admin is not None and guest is not None
    _a_call(conn, admin["id"], "0.01")
    theirs = _a_call(conn, guest["id"], "0.03")

    usage = allowed.get(f"{PREFIX}/usage").json()
    assert usage["all_accounts"] is True
    assert usage["total"]["calls"] == 2
    assert [(a["account"], a["calls"]) for a in usage["accounts"]] == [
        ("suivi-guest", 1),
        ("suivi-admin", 1),
    ]
    calls = allowed.get(f"{PREFIX}/calls").json()["calls"]
    assert [c["account"] for c in calls] == ["suivi-guest", "suivi-admin"]
    detail = allowed.get(f"{PREFIX}/calls/{theirs}")
    assert detail.status_code == 200
    assert detail.json()["account"] == "suivi-guest"
    events = allowed.get(f"{PREFIX}/events", params={"q": "test.call"}).json()["events"]
    assert sorted(e["account"] for e in events) == ["suivi-admin", "suivi-guest"]


def test_without_the_setting_each_account_sees_only_its_own(client: TestClient):
    usage = client.get(f"{PREFIX}/usage").json()
    assert usage["all_accounts"] is False
    assert usage["accounts"] == []
