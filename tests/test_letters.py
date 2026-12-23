"""Cover letters: the model writes the slots, code checks each one, the user decides."""

import dataclasses
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from jobingo.domain.letter import LetterProposal, LetterSources, SlotSpec, validate_slot
from jobingo.domain.letter_adaptation import AdaptedParagraph, check_adaptations
from jobingo.domain.offers import ExtractedOffer
from jobingo.domain.style import StyleGuide
from jobingo.llm.fake import FakeLLMClient
from jobingo.llm.journal import render_prompt
from jobingo.llm.tasks.adapt_letter import AdaptLetterOutput
from jobingo.llm.tasks.draft_letter import (
    DRAFT_LETTER_TASK,
    AchievementInput,
    DraftLetterInput,
    LetterSlotInput,
)
from jobingo.llm.tasks.extract_offer import ExtractOfferOutput
from jobingo.render.letter import french_date
from jobingo.render.pdf import engine_available
from jobingo.render.verify import compact, extract_pdf_text

needs_engine = pytest.mark.skipif(not engine_available(), reason="WeasyPrint needs Pango")
FIXTURE = (Path(__file__).parent / "fixtures" / "cv.fr.md").read_text(encoding="utf-8")
SOURCES = LetterSources(
    realisations="Migration de 120 tâches ETL vers Airflow",
    offre="Data engineer\nPlume Énergie\nPlateforme de données.",
    notes_entreprise="Produit utilisé par 300 collectivités.",
)
ONLY_CV = SlotSpec(name="adequation", max_words=20, sources=["realisations"])


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("J'ai migré 120 tâches vers Airflow.", None),
        ("J'ai migré 150 tâches vers Airflow.", "chiffre absent des sources : 150"),
        # The figure is in the notes, but this slot may only use the CV.
        ("Vos 300 collectivités m'intéressent.", "chiffre absent des sources : 300"),
        (" ".join(["mot"] * 21), "21 mots, le modèle en autorise 20"),
        ("Fort de mon expérience, j'ai migré des tâches.", "tournure interdite"),
    ],
)
def test_a_slot_keeps_to_its_sources_and_limits(text: str, reason: str | None):
    style = StyleGuide(forbidden=["fort de mon expérience"])
    refused = validate_slot(text, ONLY_CV, SOURCES, style)
    if reason is None:
        assert refused is None
    else:
        assert refused is not None and refused.startswith(reason)


def test_a_slot_without_declared_sources_may_use_all():
    open_slot = SlotSpec(name="accroche", max_words=60)
    assert validate_slot("Vos 300 collectivités.", open_slot, SOURCES, StyleGuide()) is None


def test_dates_are_written_in_french_and_a_figure_keeps_its_unit():
    from datetime import date

    from jobingo.render.letter import paragraphs

    assert french_date(date(2026, 11, 1)) == "1er novembre 2026"
    assert french_date(date(2026, 8, 15)) == "15 août 2026"
    assert paragraphs("De 20 à 85 %,\nsur 60 k€.\n\nSuite.") == [
        "De 20 à 85\u00a0%, sur 60\u00a0k€.",
        "Suite.",
    ]


def test_the_wire_pairs_fold_into_slots():
    proposal = LetterProposal.model_validate(
        {"slots": [{"name": "accroche", "text": "Bonjour"}], "cited_ids": ["nordlys"]}
    )
    assert proposal.slots == {"accroche": "Bonjour"}


# --- Through the API -------------------------------------------------------------------------


class _Wire(BaseModel):
    slots: list[dict[str, str]]
    cited_ids: list[str] = []


GOOD = _Wire(
    slots=[
        {
            "name": "accroche",
            "text": "Votre poste de data engineer chez Plume Énergie m'intéresse.",
        },
        {
            "name": "adequation",
            "text": "J'ai migré 120 tâches ETL de cron vers Airflow, comme chez Stratus.",
        },
        {"name": "motivation", "text": "Votre plateforme sert 400 collectivités."},
    ],
    cited_ids=["nordlys-01", "inconnu"],
)


@pytest.fixture
def application(client: TestClient) -> int:
    fake = FakeLLMClient()
    client.app.state.llm_client = fake  # type: ignore[attr-defined]
    current = client.get("/api/cv/fr").json()
    client.put(
        "/api/cv/fr",
        json={"draft": {"mode": "text", "text": FIXTURE}, "expected_sha256": current["sha256"]},
    )
    offer = ExtractedOffer(
        title="Data engineer", company_name="Plume Énergie", description_md="Plateforme."
    )
    fake.queue("extract_offer", ExtractOfferOutput(offers=[offer]))
    [stored] = client.post("/api/offers/intake", json={"text": "x"}).json()["offers"]
    app_id: int = client.post(f"/api/offers/{stored['id']}/application").json()["id"]
    notes = {"notes": "Produit utilisé par 300 collectivités."}
    assert client.put(f"/api/applications/{app_id}/company-notes", json=notes).status_code == 204
    return app_id


def _fake(client: TestClient) -> FakeLLMClient:
    return client.app.state.llm_client  # type: ignore[attr-defined, no-any-return]


def _propose(client: TestClient, app_id: int, answer: Any = GOOD) -> Any:
    _fake(client).queue("draft_letter", answer)
    response = client.post(f"/api/applications/{app_id}/letters")
    assert response.status_code == 201, response.text
    return response.json()


def test_a_letter_keeps_accepted_slots_and_empties_refused_ones(
    client: TestClient, application: int
):
    letter = _propose(client, application)
    slots = {p["id"]: p for p in letter["paragraphs"]}

    assert slots["accroche"]["text"].startswith("Votre poste")
    assert slots["adequation"]["text"].startswith("J'ai migré 120")
    refused = slots["motivation"]
    assert refused["text"] == ""
    assert refused["proposed"] == "Votre plateforme sert 400 collectivités."
    assert refused["rejected_reason"] == "chiffre absent des sources : 400"
    assert slots["adequation"]["unsourced_names"] == ["Stratus"]  # not in the CV
    assert letter["cited_ids"] == ["nordlys-01"]
    assert letter["warnings"] == ["réalisation citée inconnue, ignorée : « inconnu »"]
    assert letter["problems"] == ["« Motivation » est vide"]
    assert letter["recipient"] == "Plume Énergie"
    _, prompt = _fake(client).prompts[-1]
    assert prompt.system is not None and "Produit utilisé par 300 collectivités." in prompt.system
    [listed] = client.get(f"/api/applications/{application}/letters").json()
    assert listed["id"] == letter["id"]


def _save(client: TestClient, letter: Any, paragraphs: list[dict[str, str]]) -> Any:
    body = {"paragraphs": paragraphs, "recipient": "Camille Roux"}
    return client.put(f"/api/letters/{letter['id']}/content", json=body)


def test_the_user_writes_what_was_refused_and_reorders(client: TestClient, application: int):
    letter = _propose(client, application)
    kept = [{key: p[key] for key in ("id", "name", "text")} for p in letter["paragraphs"]]
    kept[2]["text"] = "Votre plateforme sert 400 collectivités, je l'ai vérifié."

    saved = _save(client, letter, [kept[2], kept[0]]).json()

    assert (saved["problems"], saved["recipient"]) == ([], "Camille Roux")
    assert [p["id"] for p in saved["paragraphs"]] == ["motivation", "accroche"]
    assert saved["paragraphs"][0]["rejected_reason"]  # the trail stays
    assert _save(client, letter, [kept[0], kept[0]]).status_code == 422


@needs_engine
def test_a_letter_is_composed_with_no_model_at_all(client: TestClient, application: int):
    client.app.state.llm_client = None  # type: ignore[attr-defined]
    response = client.post(f"/api/applications/{application}/letters/empty")
    assert response.status_code == 201, response.text
    letter = response.json()
    assert (letter["paragraphs"], letter["llm_call_id"]) == ([], None)
    assert letter["problems"] == ["la lettre est vide"]
    assert (letter["recipient"], letter["offer_description"]) == ("Plume Énergie", "Plateforme.")

    block = {"id": "b-1", "name": "Accroche film", "text": "J'aime les tournages de nuit."}
    free = {"id": "b-2", "name": "Paragraphe libre", "text": "Et les fins de montage."}
    assert _save(client, letter, [free, block]).json()["problems"] == []

    text = compact(extract_pdf_text(client.get(f"/api/letters/{letter['id']}/pdf").content))
    assert text.index(compact(free["text"])) < text.index(compact(block["text"]))
    assert client.post("/api/applications/999/letters/empty").status_code == 404


@needs_engine
def test_the_pdf_puts_the_identity_back_at_render_time(client: TestClient, application: int):
    client.put(
        "/api/identity",
        json={
            "name": "Alex Moreau",
            "email": "alex@example.org",
            "phone": "",
            "address": "Lyon",
            "linkedin": "",
            "github": "",
        },
    )
    letter = _propose(client, application)

    response = client.get(f"/api/letters/{letter['id']}/pdf")

    assert response.status_code == 200
    assert response.headers["x-page-count"] == "1"
    assert 'filename="lettre-alex-moreau.pdf"' in response.headers["content-disposition"]
    text = compact(extract_pdf_text(response.content))
    assert compact("Alex Moreau") in text
    assert compact("Objet : candidature — Data engineer") in text
    assert compact("J'ai migré 120 tâches ETL") in text
    # The text to paste into an e-mail says the same, without the page's heading.
    pasted = client.get(f"/api/letters/{letter['id']}/text").json()
    assert pasted["subject"] == "Candidature — Data engineer"
    lines = pasted["body"].split("\n\n")
    assert (lines[0], lines[-1]) == ("Madame, Monsieur,", "Alex Moreau")
    assert "alex@example.org" not in pasted["body"]
    assert all(compact(line) in text for line in lines)
    # The identity went into the PDF, never into the prompt.
    _, prompt = _fake(client).prompts[-1]
    assert "Alex" not in (prompt.system or "") + prompt.user


def test_no_letter_without_a_key_or_an_application(client: TestClient, application: int):
    assert client.post("/api/applications/999/letters").status_code == 404
    client.app.state.llm_client = None  # type: ignore[attr-defined]
    assert client.post(f"/api/applications/{application}/letters").status_code == 503
    assert client.get("/api/letters/999").status_code == 404


def test_a_letter_is_deleted_for_good(client: TestClient, application: int):
    letter = _propose(client, application)

    assert client.delete(f"/api/letters/{letter['id']}").status_code == 204

    assert client.get(f"/api/letters/{letter['id']}").status_code == 404
    assert client.get(f"/api/applications/{application}/letters").json() == []
    assert client.delete(f"/api/letters/{letter['id']}").status_code == 404


# --- the user's blocks ---------------------------------------------------------------

REFERENCE = (
    "Madame, Monsieur,\n\n"
    "Votre équipe construit des outils sobres, et c'est précisément ce que je cherche.\n"
    "Chez Brindille, j'ai conduit la refonte de 14 services sans arrêt de production.\n"
    "Je serais heureux d'en parler avec vous. Alex Moreau"
)


def test_a_passage_the_model_copies_from_a_block_is_refused():
    open_slot = SlotSpec(name="accroche", max_words=60)
    copied = "Votre équipe construit des outils sobres, et c'est ce que je recherche."
    reason = validate_slot(copied, open_slot, SOURCES, StyleGuide(), reference=REFERENCE)
    assert reason is not None
    assert reason.startswith("passage recopié de vos blocs")
    inspired = "Votre plateforme de données est sobre, et c'est ce qui m'attire chez vous."
    assert validate_slot(inspired, open_slot, SOURCES, StyleGuide(), reference=REFERENCE) is None


def test_without_a_reference_letter_the_prompt_is_v4_word_for_word():
    """v5 was measured as v4 on every case without a reference letter."""
    payload = DraftLetterInput(
        lang="fr",
        offer_title="Data engineer",
        offer_company="Plume Énergie",
        offer_description="Plateforme.",
        template_name="lettre-classique",
        slots=[LetterSlotInput(name="accroche", max_words=60)],
        achievements=[AchievementInput(id="r-1", text="Migration vers Airflow")],
    )
    v5 = render_prompt(DRAFT_LETTER_TASK, payload, [])
    v4_task = dataclasses.replace(
        DRAFT_LETTER_TASK,
        user_template="draft_letter.v4.md",
        system_template="draft_letter.v4.system.md",
        prompt_version=4,
    )
    v4 = render_prompt(v4_task, payload, [])
    assert (v5.system, v5.user) == (v4.system, v4.user)
    with_reference = render_prompt(
        DRAFT_LETTER_TASK, payload.model_copy(update={"reference_letter": "Ma lettre."}), []
    )
    assert with_reference.system is not None
    assert "<lettre_de_reference>\nMa lettre.\n</lettre_de_reference>" in with_reference.system


def test_the_blocks_set_the_tone_of_a_draft_and_are_never_its_source(
    client: TestClient, application: int
):
    client.put(
        "/api/identity",
        json={
            "name": "Alex Moreau",
            "email": "",
            "phone": "",
            "address": "",
            "linkedin": "",
            "github": "",
        },
    )
    block = client.post("/api/letter-blocks", json={"name": "Modèle", "text": REFERENCE}).json()

    answer = _Wire(
        slots=[
            {"name": "accroche", "text": "Votre poste de data engineer m'intéresse."},
            # A figure from the reference letter: not a source, so refused.
            {"name": "adequation", "text": "J'ai refondu 14 services sans arrêt."},
            {"name": "motivation", "text": "Je serais heureux d'en parler avec vous."},
        ]
    )
    letter = _propose(client, application, answer)

    _, prompt = _fake(client).prompts[-1]
    assert prompt.system is not None and "<lettre_de_reference>" in prompt.system
    assert "Alex Moreau" not in prompt.system  # redacted like every other field
    slots = {p["id"]: p for p in letter["paragraphs"]}
    assert slots["accroche"]["text"]
    assert slots["adequation"]["rejected_reason"] == "chiffre absent des sources : 14"

    # Without a block, the next prompt has no reference block.
    assert client.delete(f"/api/letter-blocks/{block['id']}").status_code == 204
    _propose(client, application)
    _, prompt = _fake(client).prompts[-1]
    assert prompt.system is not None and "<lettre_de_reference>" not in prompt.system


def test_blocks_are_named_edited_ordered_and_deleted(client: TestClient):
    def create(name: str, text: str = "Un paragraphe.") -> Any:
        return client.post("/api/letter-blocks", json={"name": name, "text": text})

    def names() -> list[str]:
        return [block["name"] for block in client.get("/api/letter-blocks").json()]

    first, second, third = (create(name).json()["id"] for name in ("Accroche", "Budget", "Fin"))
    assert names() == ["Accroche", "Budget", "Fin"]
    taken = create("accroche")
    assert taken.status_code == 409 and "déjà" in taken.json()["message"]
    assert create(" ").status_code == 422

    edit = {"name": "Accroche film", "text": "J'aime les tournages."}
    assert client.put(f"/api/letter-blocks/{first}", json=edit).json()["text"] == edit["text"]
    assert client.put(f"/api/letter-blocks/{second}", json=edit).status_code == 409
    # An id left out keeps its place after the others.
    client.put("/api/letter-blocks/order", json={"ids": [third, first]})
    assert names() == ["Fin", "Accroche film", "Budget"]
    assert client.delete(f"/api/letter-blocks/{first}").status_code == 204
    assert client.delete(f"/api/letter-blocks/{first}").status_code == 404
    assert names() == ["Fin", "Budget"]


@pytest.mark.parametrize(
    "contact", ["alex@example.org", "06 12 34 56 78", "linkedin.com/in/alex-moreau"]
)
def test_a_block_with_contact_details_is_refused(client: TestClient, contact: str):
    response = client.post(
        "/api/letter-blocks", json={"name": "Fin", "text": f"Écrivez-moi : {contact}"}
    )
    assert response.status_code == 409
    assert contact.split("/")[0] in response.json()["message"]
    assert client.get("/api/letter-blocks").json() == []


# --- adapting the user's paragraphs --------------------------------------------------------


def test_an_adaptation_keeps_to_the_sources_and_the_length():
    originals = {"a": "J'ai suivi 4 budgets.", "b": "Je suis prête.", "c": "Bonjour."}
    answer = [
        AdaptedParagraph(id="a", text="J'ai suivi 4 budgets, comme ceux de Plume."),
        AdaptedParagraph(id="a", text="Une seconde version."),
        AdaptedParagraph(id="b", text="Je suis prête."),
        AdaptedParagraph(id="inconnu", text="Un ajout."),
    ]
    checked = check_adaptations(originals, answer, "Plume cherche 12 personnes.", 7)
    assert list(checked) == ["a"]  # unchanged, unknown and repeated are dropped
    assert (checked["a"].rejected_reason, checked["a"].unsourced_names) == ("", [])

    def reason(text: str) -> str:
        found = check_adaptations(originals, [AdaptedParagraph(id="c", text=text)], "", 7)
        return found["c"].rejected_reason

    assert reason("Bonjour, j'ai 9 ans de métier.") == "chiffre absent des sources : 9"
    assert reason("mot " * 27).startswith("27 mots, 26 au plus")
    assert "nom est masqué" in reason("Bonjour, [CANDIDAT].")
    assert "coordonnée" in reason("Bonjour, alex@example.org.")


def test_the_model_proposes_and_the_user_decides(client: TestClient, application: int):
    letter = client.post(f"/api/applications/{application}/letters/empty").json()
    path = f"/api/letters/{letter['id']}"
    assert client.post(f"{path}/adapt", json={}).status_code == 400  # nothing written yet
    mine = [
        {"id": "a", "name": "Accroche", "text": "J'aime les données utiles."},
        {"id": "b", "name": "Budget", "text": "J'ai suivi des budgets."},
        {"id": "c", "name": "Fin", "text": "À bientôt."},
    ]
    _save(client, letter, mine)
    answer = AdaptLetterOutput(
        paragraphs=[
            AdaptedParagraph(id="a", text="J'aime les données utiles, comme chez Plume Énergie."),
            AdaptedParagraph(id="b", text="J'ai suivi 40 budgets."),
        ]
    )
    _fake(client).queue("adapt_letter", answer)

    adapted = client.post(f"{path}/adapt", json={"paragraph_ids": ["a", "b"]}).json()

    paragraphs = {p["id"]: p for p in adapted["paragraphs"]}
    assert [p["text"] for p in adapted["paragraphs"]] == [p["text"] for p in mine]  # untouched
    assert paragraphs["a"]["adaptation"]["rejected_reason"] == ""
    assert "40" in paragraphs["b"]["adaptation"]["rejected_reason"]
    _, prompt = _fake(client).prompts[-1]
    assert "[à adapter | id=a |" in prompt.user and "[contexte | id=c |" in prompt.user

    # Once the paragraph is edited, a proposal made for the former text is not shown.
    mine[0]["text"] = "Autre chose."
    edited = _save(client, letter, mine).json()
    assert edited["paragraphs"][0]["adaptation"] is None
    settled = {"paragraph": "b", "accepted": False}
    assert client.post(f"{path}/adaptations/settle", json=settled).status_code == 204
    assert client.post(f"{path}/adaptations/settle", json=settled).status_code == 404
    assert client.get(path).json()["paragraphs"][1]["adaptation"] is None

    mine[2]["text"] = "Écrivez-moi : alex@example.org"
    _save(client, letter, mine)
    response = client.post(f"{path}/adapt", json={})
    assert response.status_code == 400 and "« Fin »" in response.json()["message"]
