"""Offers corrected and deleted by the user, from the Offres screens."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from tests.ratings import rated

from jobingo.domain.offers import ExtractedOffer
from jobingo.llm.fake import FakeLLMClient
from jobingo.llm.tasks.extract_offer import ExtractOfferOutput
from jobingo.llm.tasks.score_offer import ScoreOfferOutput

FIXTURE = (Path(__file__).parent / "fixtures" / "cv.fr.md").read_text(encoding="utf-8")
# The extraction missed the salary, as the user saw it happen.
DATA = ExtractedOffer(
    title="Data engineer",
    company_name="Plume Énergie",
    locations=["Lyon"],
    contract="CDI",
    description_md="Pipelines Airflow.",
)
RATINGS = ScoreOfferOutput(
    ratings=rated(8, 9, 7), salary=6, strengths=["Airflow"], summary="Bon accord."
)


@pytest.fixture
def fake(client: TestClient) -> FakeLLMClient:
    fake = FakeLLMClient()
    client.app.state.llm_client = fake  # type: ignore[attr-defined]
    current = client.get("/api/cv/fr").json()
    client.put(
        "/api/cv/fr",
        json={"draft": {"mode": "text", "text": FIXTURE}, "expected_sha256": current["sha256"]},
    )
    return fake


def _intake(client: TestClient, fake: FakeLLMClient, *offers: ExtractedOffer) -> list[Any]:
    fake.queue("extract_offer", ExtractOfferOutput(offers=list(offers)))
    for _ in offers:
        fake.queue("score_offer", RATINGS)
    response = client.post("/api/offers/intake", json={"text": "Des offres."})
    assert response.status_code == 201, response.text
    return response.json()["offers"]


def _edit(offer: dict[str, Any], **changes: Any) -> dict[str, Any]:
    fields = (
        "title",
        "company_name",
        "locations",
        "contract",
        "remote",
        "salary_min",
        "salary_max",
        "salary_period",
        "url",
        "description_md",
    )
    return {name: offer[name] for name in fields} | changes


def test_a_missed_salary_is_corrected_and_the_score_goes_stale(
    client: TestClient, fake: FakeLLMClient
):
    [offer] = _intake(client, fake, DATA)
    assert offer["salary_min"] is None
    assert client.get("/api/offers/stale").json() == {"count": 0}

    response = client.put(
        f"/api/offers/{offer['id']}", json=_edit(offer, salary_min=55000, salary_max=62000)
    )

    assert response.status_code == 200, response.text
    edited = response.json()
    assert (edited["salary_min"], edited["salary_max"]) == (55000, 62000)
    assert edited["current_score"]["stale"]  # not redone behind the user's back
    assert client.get("/api/offers/stale").json() == {"count": 1}
    fake.queue("score_offer", RATINGS)
    rescored = client.post(f"/api/offers/{offer['id']}/score").json()
    assert not rescored["current_score"]["stale"]


def test_a_monthly_salary_is_stored_as_stated_and_rated_over_a_year(
    client: TestClient, fake: FakeLLMClient
):
    internship = DATA.model_copy(
        update={"contract": "stage", "salary_min": 1400, "salary_period": "mois"}
    )
    [offer] = _intake(client, fake, internship)
    assert (offer["salary_min"], offer["salary_period"]) == (1400, "mois")
    assert "Salaire : 16800 - None" in fake.prompts[-1][1].user

    # A yearly amount from another source does not mix with the monthly one.
    [merged] = _intake(client, fake, DATA.model_copy(update={"salary_max": 30000}))
    assert (merged["id"], merged["salary_max"]) == (offer["id"], None)
    edit = _edit(merged, salary_min=1450, salary_max=1500)
    edited = client.put(f"/api/offers/{offer['id']}", json=edit).json()
    assert (edited["salary_max"], edited["salary_period"]) == (1500, "mois")
    applied = client.post(f"/api/offers/{offer['id']}/application").json()
    assert applied["salary_period"] == "mois"


def test_a_correction_is_kept_and_the_offer_still_merges_under_its_new_name(
    client: TestClient, fake: FakeLLMClient
):
    [offer] = _intake(client, fake, DATA)
    corrected = _edit(
        offer, title="Data engineer senior", locations=["Lyon", " ", "lyon", "Grenoble"]
    )
    edited = client.put(f"/api/offers/{offer['id']}", json=corrected).json()
    assert edited["locations"] == ["Lyon", "Grenoble"]

    # A later source with the corrected name completes the same row, never overwrites it.
    again = DATA.model_copy(
        update={"title": "Data engineer senior", "contract": "CDD", "salary_min": 50000}
    )
    fake.queue("extract_offer", ExtractOfferOutput(offers=[again]))
    fake.queue("score_offer", RATINGS)
    result = client.post("/api/offers/intake", json={"text": "La même."}).json()

    assert result["merged_ids"] == [offer["id"]]
    [stored] = client.get("/api/offers").json()
    assert stored["contract"] == "CDI"
    assert stored["salary_min"] == 50000


@pytest.mark.parametrize(
    "changes",
    [
        {"title": " "},
        {"salary_min": 70000, "salary_max": 60000},
        {"url": "javascript:alert(1)"},
        {"contract": "CDD de 12 mois"},
    ],
)
def test_an_invalid_correction_is_refused(
    client: TestClient, fake: FakeLLMClient, changes: dict[str, Any]
):
    [offer] = _intake(client, fake, DATA)
    response = client.put(f"/api/offers/{offer['id']}", json=_edit(offer, **changes))
    assert response.status_code == 422
    assert client.get(f"/api/offers/{offer['id']}").json()["title"] == "Data engineer"


def test_a_correction_cannot_turn_an_offer_into_another_stored_one(
    client: TestClient, fake: FakeLLMClient
):
    lead = ExtractedOffer(title="Tech Lead", company_name="Voltéo", locations=["Grenoble"])
    first, second = _intake(client, fake, DATA, lead)
    response = client.put(
        f"/api/offers/{second['id']}",
        json=_edit(second, title="Data engineer", company_name="Plume Énergie", locations=["Lyon"]),
    )
    assert response.status_code == 409
    assert "Supprimez" in response.json()["message"]
    assert client.put("/api/offers/999999", json=_edit(first)).status_code == 404


def test_an_offer_is_deleted_with_its_scores(client: TestClient, fake: FakeLLMClient):
    [offer] = _intake(client, fake, DATA)

    assert client.delete(f"/api/offers/{offer['id']}").status_code == 204

    assert client.get("/api/offers").json() == []
    assert client.get(f"/api/offers/{offer['id']}").status_code == 404
    assert client.delete(f"/api/offers/{offer['id']}").status_code == 404
    # Pasted again, it comes back as a new offer.
    [back] = _intake(client, fake, DATA)
    assert back["id"] != offer["id"]


def test_an_offer_goes_with_its_application_only_once_confirmed(
    client: TestClient, fake: FakeLLMClient
):
    [offer] = _intake(client, fake, DATA)
    path = f"/api/offers/{offer['id']}"
    assert client.get(f"{path}/applications").json() == []
    app_id = client.post(f"{path}/application").json()["id"]
    send = {"to": ["camille@volteo.test"], "subject": "Ma candidature", "body": "Bonjour."}
    waiting = client.post("/api/actions", json=send | {"application_id": app_id}).json()

    [follower] = client.get(f"{path}/applications").json()
    assert (follower["id"], follower["title"]) == (app_id, "Data engineer")
    assert (follower["status"], follower["waiting_sends"]) == ("a_postuler", 1)

    # Not confirmed, or confirmed on an outdated list: nothing changes.
    for query in ("", f"?applications={app_id + 1}"):
        assert client.delete(f"{path}{query}").status_code == 409
        assert client.get(f"/api/applications/{app_id}").status_code == 200

    assert client.delete(f"{path}?applications={app_id}").status_code == 204

    assert client.get(path).status_code == 404
    assert client.get(f"/api/applications/{app_id}").status_code == 404
    assert client.get("/api/applications").json() == []
    # The waiting send can no longer leave; the record keeps it.
    assert client.get(f"/api/actions/{waiting['id']}").json()["status"] == "rejected"
