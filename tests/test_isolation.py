"""One account never reaches another's data.

Account A builds one of everything the app stores. Account B then asks for every route
of the contract with A's ids, reads and writes alike, and must get nothing: no success,
and A's data unchanged afterwards. The routes are read from the contract, so a route
added later is asked too.
"""

import base64
import re
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from tests.accounts import TEST_USERNAME, log_in_as
from tests.images import png_bytes
from tests.test_cv_drafts import FIXTURE, PROPOSAL
from tests.test_letters import GOOD

from jobingo.config import Settings
from jobingo.db import Conn
from jobingo.domain.offers import ExtractedOffer
from jobingo.llm.fake import FakeLLMClient
from jobingo.llm.tasks.extract_offer import ExtractOfferOutput
from jobingo.services.accounts import get_account
from jobingo_api.main import create_app

# A valid body for each write that names one of A's resources, in its path or its body,
# so that B's request reaches the code that must refuse it, not the validation.
BODIES: dict[str, Any] = {
    "PUT /api/cv/drafts/{draft_id}/choices": {
        "kept_ids": [],
        "texts": {},
        "options": {"photo": False, "panneau_competences": False, "loisirs": False},
    },
    "POST /api/applications/{application_id}/events": {
        "type": "note",
        "occurred_at": "2026-11-20",
        "note": "Une note de B.",
    },
    "PUT /api/applications/{application_id}/contact": {"email": "b@example.org"},
    "PUT /api/applications/{application_id}/rating": {"rating": 1},
    "PUT /api/applications/{application_id}/company-notes": {"notes": "Notes de B."},
    "PUT /api/letters/{letter_id}/content": {"paragraphs": []},
    "POST /api/letters/{letter_id}/adapt": {},
    "POST /api/letters/{letter_id}/adaptations/settle": {"paragraph": "accroche", "accepted": True},
    "PUT /api/letter-blocks/{block_id}": {"name": "De B", "text": "Un texte de B."},
    "PUT /api/mail/messages/{message_id}/application": {"application_id": None},
    "PUT /api/mail/messages/{message_id}/hidden": {"hidden": True},
    "POST /api/mail/messages/{message_id}/reply-draft": {"intent": "remercier"},
    "POST /api/actions/{action_id}/approve": {"payload_hash": "0" * 64},
    "PUT /api/offers/{offer_id}/decision": {"decision": "dismissed"},
    "PUT /api/offers/{offer_id}": {"title": "L'offre de B."},
}
# What A shows, read before and after B's requests: none of it may change.
SNAPSHOT = [
    "/api/cv/fr",
    "/api/identity",
    "/api/offers",
    "/api/applications",
    "/api/actions",
    "/api/mail/messages",
    "/api/objectives",
    "/api/letter-blocks",
]


@pytest.fixture
def owner(client: TestClient, conn: Conn) -> dict[str, int]:
    """A's resources, made through the API as a user would, and their ids."""
    fake = FakeLLMClient(model="claude-sonnet-5-5")
    client.app.state.llm_client = fake  # type: ignore[attr-defined]
    current = client.get("/api/cv/fr").json()
    saved = client.put(
        "/api/cv/fr",
        json={"draft": {"mode": "text", "text": FIXTURE}, "expected_sha256": current["sha256"]},
    )
    assert saved.status_code == 200, saved.text
    client.put("/api/identity", json={"name": "Alex Moreau", "email": "alex@jobingo.test"})
    client.put("/api/identity/photo", json={"data_base64": _base64(png_bytes())})

    offer = ExtractedOffer(title="Data engineer", company_name="Voltéo", description_md="Data.")
    fake.queue("extract_offer", ExtractOfferOutput(offers=[offer]))
    [stored] = client.post("/api/offers/intake", json={"text": "Une offre."}).json()["offers"]
    app_id = client.post(f"/api/offers/{stored['id']}/application").json()["id"]
    client.put(f"/api/applications/{app_id}/company-notes", json={"notes": "Notes de A."})
    event = client.post(
        f"/api/applications/{app_id}/events",
        json=BODIES["POST /api/applications/{application_id}/events"] | {"note": "Une note de A."},
    )
    assert event.status_code in (200, 201), event.text

    fake.queue("select_cv_content", PROPOSAL)
    draft = client.post(f"/api/applications/{app_id}/cv-drafts")
    assert draft.status_code == 201, draft.text
    fake.queue("draft_letter", GOOD)
    letter = client.post(f"/api/applications/{app_id}/letters")
    assert letter.status_code == 201, letter.text
    block = client.post("/api/letter-blocks", json={"name": "Accroche", "text": "Bonjour."})
    assert block.status_code == 201, block.text

    user = get_account(conn, TEST_USERNAME)
    assert user is not None
    message = conn.execute(
        "INSERT INTO messages (user_id, mailbox, folder, message_id, thread_id, in_reply_to,"
        " from_addr, to_addrs, subject, body_text, body_html, list_unsubscribe, received_at,"
        " kind) VALUES (%s, 'alex@jobingo.test', 'INBOX', '<a@volteo.test>', '<a@volteo.test>',"
        " '', 'camille@volteo.test', 'alex@jobingo.test', 'Entretien', 'Bonjour.', '', false,"
        " %s, 'message') RETURNING id",
        (user.id, datetime(2026, 11, 20, tzinfo=UTC)),
    ).fetchone()
    assert message is not None

    action = client.post(
        "/api/actions",
        json={
            "application_id": app_id,
            "to": ["camille@volteo.test"],
            "subject": "Ma candidature",
            "body": "Bonjour,\n\nVoici.\n",
            "attachments": [{"kind": "cv"}],
        },
    )
    assert action.status_code == 201, action.text
    [document] = conn.execute(
        "SELECT id FROM documents WHERE user_id = %s LIMIT 1", (user.id,)
    ).fetchall()
    [call] = conn.execute(
        "SELECT id FROM llm_calls WHERE user_id = %s LIMIT 1", (user.id,)
    ).fetchall()
    [event_id] = [
        e["id"]
        for e in client.get(f"/api/applications/{app_id}").json()["events"]
        if e["note"] == "Une note de A."
    ]
    return {
        "offer_id": stored["id"],
        "application_id": app_id,
        "event_id": event_id,
        "draft_id": draft.json()["id"],
        "letter_id": letter.json()["id"],
        "block_id": block.json()["id"],
        "message_id": message["id"],
        "action_id": action.json()["id"],
        "document_id": document["id"],
        "call_id": call["id"],
    }


def _base64(data: bytes) -> str:
    return base64.b64encode(data).decode()


@pytest.fixture
def intruder(settings: Settings, conn: Conn) -> Iterator[TestClient]:
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as other:
        other.app.state.llm_client = FakeLLMClient(model="claude-sonnet-5-5")  # type: ignore[attr-defined]
        log_in_as(other, conn, "other-account")
        yield other


def _snapshot(client: TestClient) -> dict[str, Any]:
    return {path: client.get(path).json() for path in SNAPSHOT}


def _routes_naming_ids() -> list[tuple[str, str]]:
    paths: dict[str, dict[str, Any]] = create_app().openapi()["paths"]
    return [
        (method.upper(), path)
        for path, methods in paths.items()
        for method in methods
        if re.search(r"\{[a-z_]+_id\}", path)
    ]


def test_another_account_reaches_none_of_a_resources(
    client: TestClient, intruder: TestClient, owner: dict[str, int]
):
    before = _snapshot(client)
    reached: list[str] = []

    for method, path in _routes_naming_ids():
        url = re.sub(r"\{([a-z_]+_id)\}", lambda m: str(owner[m.group(1)]), path)
        response = intruder.request(method, url, json=BODIES.get(f"{method} {path}", {}))
        if response.status_code not in (403, 404, 409):
            reached.append(f"{method} {path}: {response.status_code} {response.text[:120]}")

    assert reached == [], "\n".join(reached)
    assert _snapshot(client) == before


def test_every_write_naming_an_id_has_a_valid_body():
    """Otherwise B's request would stop at the validation and prove nothing."""
    paths = create_app().openapi()["paths"]
    with_body = {
        f"{method} {path}"
        for method, path in _routes_naming_ids()
        if "requestBody" in paths[path][method.lower()]
    }
    assert with_body <= set(BODIES)


def test_bodies_naming_a_resources_ids_are_refused(
    client: TestClient, intruder: TestClient, owner: dict[str, int]
):
    """Ids in a body, not a path: a send attaching A's letter, answering A's message."""
    before = _snapshot(client)
    attempts = [
        {"application_id": owner["application_id"]},
        {"message_id": owner["message_id"]},
        {"llm_call_id": owner["call_id"]},
    ]
    for extra in attempts:
        response = intruder.post(
            "/api/actions",
            json={"to": ["x@example.org"], "subject": "S", "body": "B"} | extra,
        )
        assert response.status_code in (400, 404, 409, 422), (extra, response.text)
    linked = intruder.put(
        f"/api/mail/messages/{owner['message_id']}/application",
        json={"application_id": owner["application_id"]},
    )
    assert linked.status_code == 404

    assert _snapshot(client) == before
    assert intruder.get("/api/actions").json() == []


def test_lists_show_only_the_accounts_own(
    client: TestClient, intruder: TestClient, owner: dict[str, int]
):
    assert intruder.get("/api/offers").json() == []
    assert intruder.get("/api/applications").json() == []
    assert intruder.get("/api/actions").json() == []
    assert intruder.get("/api/mail/messages").json() == []
    assert intruder.get("/api/identity").json()["name"] == ""
    assert intruder.get("/api/identity/photo").status_code == 404
    assert intruder.get("/api/cv/fr").json()["sha256"] != client.get("/api/cv/fr").json()["sha256"]
    assert intruder.get("/api/observability/calls").json()["calls"] == []
    events = intruder.get("/api/observability/events").json()["events"]
    assert all(e.get("llm_call_id") != owner["call_id"] for e in events)


def test_a_preference_is_the_accounts_own_and_lasts(client: TestClient, intruder: TestClient):
    assert client.get("/api/me").json()["cv_preview"] is True
    assert client.put("/api/me/preferences", json={"cv_preview": False}).status_code == 204
    assert client.get("/api/me").json()["cv_preview"] is False
    assert intruder.get("/api/me").json()["cv_preview"] is True
