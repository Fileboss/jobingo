"""With mail off, as on the hosted release, no mailbox is read and nothing is sent."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from tests.accounts import log_in_as

from jobingo.config import Settings
from jobingo.db import Conn
from jobingo_api.main import create_app

MAIL_PREFIXES = ("/api/mail", "/api/actions", "/api/documents")


@pytest.fixture
def mail_off(settings: Settings, conn: Conn) -> Iterator[TestClient]:
    # An IMAP server that does not exist: reaching it would fail loudly, not quietly.
    off = settings.model_copy(
        update={"mail_enabled": False, "mail_imap_host": "192.0.2.1", "mail_smtp_host": "192.0.2.1"}
    )
    with TestClient(create_app(off), base_url="http://127.0.0.1") as client:
        log_in_as(client, conn, "mail-off-account")
        yield client


def test_me_says_whether_mail_is_on(client: TestClient, mail_off: TestClient):
    assert client.get("/api/me").json()["mail_enabled"] is True
    assert mail_off.get("/api/me").json()["mail_enabled"] is False


def test_every_mail_and_send_route_refuses(mail_off: TestClient):
    paths = create_app().openapi()["paths"]
    answers: dict[str, int] = {}
    for path, methods in paths.items():
        if not path.startswith(MAIL_PREFIXES):
            continue
        url = path.replace("{message_id}", "1").replace("{action_id}", "1")
        url = url.replace("{document_id}", "1")
        for method in methods:
            answers[f"{method.upper()} {path}"] = mail_off.request(
                method.upper(), url, json={}
            ).status_code

    assert len(answers) > 15
    assert set(answers.values()) == {403}
    refusal = mail_off.post("/api/mail/sync").json()
    assert refusal == {"detail": "La messagerie est désactivée sur ce serveur."}


def test_the_rest_of_the_app_works_without_mail(mail_off: TestClient):
    created = mail_off.post("/api/applications", json={"title": "Data engineer"})
    assert created.status_code in (200, 201)
    assert mail_off.get(f"/api/applications/{created.json()['id']}").status_code == 200
    assert mail_off.get("/api/cv/fr").status_code == 200


def test_without_a_session_mail_routes_still_say_401_first(settings: Settings, conn: Conn):
    off = settings.model_copy(update={"mail_enabled": False})
    with TestClient(create_app(off), base_url="http://127.0.0.1") as anonymous:
        assert anonymous.post("/api/mail/sync").status_code == 401
