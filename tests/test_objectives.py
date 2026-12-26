"""The objectives: hard filters applied by code, and their preview on received offers."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from jobingo.domain.objectives import HardFilters, apply_hard_filters
from jobingo.domain.offers import ExtractedOffer, Offer
from jobingo.llm.fake import FakeLLMClient
from jobingo.llm.tasks.extract_offer import ExtractOfferOutput

NOW = datetime(2026, 11, 7, tzinfo=UTC)


def _offer(**fields: Any) -> Offer:
    base: dict[str, Any] = {
        "id": 1,
        "title": "Ingénieur backend",
        "company_name": "Stratus",
        "locations": ["Lyon 3e"],
        "contract": "CDI",
        "remote": "hybride",
        "salary_min": 55000,
        "salary_max": 62000,
        "salary_period": "an",
        "url": None,
        "description_md": "API en Python.",
        "llm_call_id": None,
        "message_id": None,
        "state": "new",
        "decision": None,
        "created_at": NOW,
        "updated_at": NOW,
    }
    return Offer.model_validate(base | fields)


def test_no_filter_eliminates_nothing():
    result = apply_hard_filters(_offer(), HardFilters())
    assert (result.passed, result.eliminated_by, result.unknown) == (True, [], [])


@pytest.mark.parametrize(
    ("filters", "offer", "reason"),
    [
        (HardFilters(contracts=["CDI"]), {"contract": "CDD"}, "contrat non retenu : CDD"),
        (HardFilters(remote=["remote"]), {}, "télétravail non retenu : hybride"),
        (HardFilters(locations=["Paris"]), {}, "lieu non retenu : Lyon 3e (à 391 km de Paris)"),
        (HardFilters(salary_min_eur=65000), {}, "salaire sous 65\u202f000 €"),
        (HardFilters(excluded_keywords=["python"]), {}, "mot-clé exclu : python"),
        (HardFilters(excluded_companies=["STRATUS "]), {}, "entreprise exclue : STRATUS"),
    ],
)
def test_a_known_value_that_fails_eliminates(
    filters: HardFilters, offer: dict[str, Any], reason: str
):
    result = apply_hard_filters(_offer(**offer), filters)
    assert not result.passed
    assert result.eliminated_by == [reason]


def test_an_unknown_value_is_flagged_never_eliminating():
    offer = _offer(contract="", remote="", locations=[], salary_min=None, salary_max=None)
    filters = HardFilters(
        contracts=["CDI"], remote=["remote"], locations=["Lyon"], salary_min_eur=60000
    )
    result = apply_hard_filters(offer, filters)
    assert result.passed
    assert result.unknown == ["contrat", "télétravail", "lieu", "salaire"]


def test_an_offer_in_several_cities_passes_on_any_one_of_them():
    offer = _offer(locations=["Paris", "Toulouse"])
    assert apply_hard_filters(offer, HardFilters(locations=["Toulouse"])).passed
    result = apply_hard_filters(offer, HardFilters(locations=["Lyon"]))
    assert result.eliminated_by == ["lieu non retenu : Paris, Toulouse (à 360 km de Lyon)"]


@pytest.mark.parametrize(
    ("accepted", "city", "passes"),
    [
        ("Paris", "Bagneux", True),  # one of six towns of that name, and near enough
        ("Paris", "Bagneux (36)", False),
        ("Paris", "92220 Bagneux", True),
        ("Paris", "Bagneux, Île-de-France", True),
        ("Paris", "Saint-Ouen", True),  # Saint-Ouen-sur-Seine, not only the villages
        ("Paris", "La Défense, Puteaux", True),
        ("Paris", "Île-de-France", True),
        ("Paris", "Saint-Quentin-en-Yvelines", True),  # not Saint-Quentin, in Aisne
        ("Île-de-France", "St-Quentin-en-Yvelines (78)", True),
        ("Paris", "Saint-Quentin", False),
        ("Paris", "La Défense", True),
        ("Paris", "Marne-la-Vallée", True),
        ("Seine-et-Marne", "Marne-la-Vallée (77)", True),
        ("Île-de-France", "Roissy CDG", True),
        ("Nice", "Sophia Antipolis", True),
        ("Paris", "Grand Est", False),  # not the village of Grand
        ("Paris", "Orléans", False),
        ("Toulouse", "Blagnac", True),
        ("Lyon", "Villeurbanne Cedex 03", True),
        ("Île-de-France", "Melun", True),
        ("Île-de-France", "Lyon", False),
        ("Bagneux (36)", "Paris 11e", False),
        ("Berlin", "Berlin Mitte", True),  # abroad: compared as text
        ("Paris", "Berlin", False),
    ],
)
def test_a_place_accepts_what_is_around_it(accepted: str, city: str, passes: bool):
    result = apply_hard_filters(_offer(locations=[city]), HardFilters(locations=[accepted]))
    assert result.passed is passes, result.eliminated_by


def test_an_exact_place_leaves_the_suburbs_out():
    filters = HardFilters(locations=["Paris"], radius_km=0)
    assert apply_hard_filters(_offer(locations=["Paris 11e"]), filters).passed
    assert not apply_hard_filters(_offer(locations=["Bagneux"]), filters).passed


def test_places_and_keywords_ignore_case_and_accents():
    offer = _offer(locations=["Saint-Étienne"], description_md="Mission en régie.")
    assert apply_hard_filters(offer, HardFilters(locations=["saint-etienne"])).passed
    result = apply_hard_filters(offer, HardFilters(excluded_keywords=["REGIE"]))
    assert result.eliminated_by == ["mot-clé exclu : REGIE"]


def test_the_top_of_the_salary_range_counts():
    assert apply_hard_filters(_offer(), HardFilters(salary_min_eur=60000)).passed
    only_low = _offer(salary_max=None)
    assert not apply_hard_filters(only_low, HardFilters(salary_min_eur=60000)).passed


def test_a_monthly_salary_is_compared_over_a_year():
    monthly = _offer(salary_min=2100, salary_max=2300, salary_period="mois")
    assert apply_hard_filters(monthly, HardFilters(salary_min_eur=27600)).passed
    result = apply_hard_filters(monthly, HardFilters(salary_min_eur=28000))
    assert result.eliminated_by == ["salaire sous 28\u202f000 €"]


# --- Through the API ---------------------------------------------------------------------


def test_never_saved_objectives_are_the_defaults(client: TestClient):
    """The former three criteria, which suit a developer: the screen offers presets."""
    view = client.get("/api/objectives").json()
    assert view["updated_at"] is None
    assert [(c["label"], c["weight"]) for c in view["objectives"]["criteria"]] == [
        ("Mission", 1),
        ("Stack technique", 1),
        ("Culture", 1),
    ]
    assert view["offers"] == []


def test_the_users_own_criteria_are_kept_in_order(client: TestClient):
    criteria = [
        {"label": " Secteur ", "description": "culture et environnement", "weight": 1.5},
        {"label": "Évolution", "description": "", "weight": 0},
    ]
    saved = client.put("/api/objectives", json={"criteria": criteria}).json()
    assert saved["objectives"]["criteria"] == [
        {"label": "Secteur", "description": "culture et environnement", "weight": 1.5},
        {"label": "Évolution", "description": "", "weight": 0},
    ]
    assert client.get("/api/objectives").json()["objectives"] == saved["objectives"]


def test_the_screen_shows_how_each_place_is_understood(client: TestClient):
    names = ["Toulouse", "Montreuil", "Bretagne", "Atlantide"]
    response = client.get("/api/objectives/places", params={"name": names, "radius_km": 30})
    toulouse, montreuil, bretagne, unknown = response.json()
    assert toulouse["towns"] == ["Toulouse (31)"] and "Colomiers" in toulouse["covers"]
    assert montreuil["towns"][0] == "Montreuil (93)" and len(montreuil["towns"]) > 1
    assert bretagne["whole_area"] and "Rennes" in bretagne["covers"]
    assert (unknown["towns"], unknown["covered"]) == ([], 0)


def test_a_minimum_salary_of_zero_is_kept(client: TestClient):
    """For an internship: 0 € a year is a minimum, not an empty field."""
    saved = client.put("/api/objectives", json={"hard_filters": {"salary_min_eur": 0}}).json()
    assert saved["objectives"]["hard_filters"]["salary_min_eur"] == 0


def test_saved_filters_show_which_offers_pass(client: TestClient):
    fake = FakeLLMClient()
    client.app.state.llm_client = fake  # type: ignore[attr-defined]
    fake.queue(
        "extract_offer",
        ExtractOfferOutput(
            offers=[
                ExtractedOffer(title="Data engineer", company_name="Plume", contract="CDI"),
                ExtractedOffer(title="Développeur Java", company_name="Banque", contract="CDD"),
                ExtractedOffer(title="Tech Lead", company_name="Voltéo"),
            ]
        ),
    )
    client.post("/api/offers/intake", json={"text": "Trois offres."})

    saved = client.put(
        "/api/objectives",
        json={
            "hard_filters": {"contracts": ["CDI"], "excluded_keywords": ["java"]},
            "criteria": [{"label": "Mission", "weight": 2}, {"label": "Culture", "weight": 0.5}],
            "preferences": "  Plateformes de données, en Python.  ",
        },
    ).json()

    assert saved["updated_at"] is not None
    assert saved["objectives"]["preferences"] == "Plateformes de données, en Python."
    by_title = {offer["title"]: offer for offer in saved["offers"]}
    assert by_title["Data engineer"]["passed"]
    assert by_title["Développeur Java"]["eliminated_by"] == [
        "contrat non retenu : CDD",
        "mot-clé exclu : java",
    ]
    assert by_title["Tech Lead"]["passed"]
    assert by_title["Tech Lead"]["unknown"] == ["contrat"]
    assert client.get("/api/objectives").json() == saved


@pytest.mark.parametrize(
    "body",
    [
        {"hard_filters": {"contracts": ["permanent"]}},
        {"criteria": [{"label": "Mission", "weight": 9}]},
        {"criteria": []},
        {"criteria": [{"label": f"Critère {i}"} for i in range(7)]},
        {"criteria": [{"label": "Mission"}, {"label": "mission"}]},
        {"criteria": [{"label": " "}]},
        {"hard_filters": {"salary_min_eur": -1}},
        {"preferences": "x" * 4001},
    ],
)
def test_out_of_range_objectives_are_refused(client: TestClient, body: dict[str, Any]):
    assert client.put("/api/objectives", json=body).status_code == 422
