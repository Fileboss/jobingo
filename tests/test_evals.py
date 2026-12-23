"""The eval harness, without the API: a fake answers behind the real cache and cap."""

import json
from decimal import Decimal
from pathlib import Path

import anthropic
import pytest
from pydantic import BaseModel

from evals.harness import CachingClient, EvalBudgetExceededError, EvalConfig, Workspace
from evals.run import run_suite
from evals.suites import SUITES, load_cases, run_select_cv
from jobingo.domain.letter_adaptation import AdaptedParagraph
from jobingo.llm.anthropic_client import AnthropicLLMClient
from jobingo.llm.client import LLMUnavailable, LLMValidationError, Prompt, Usage
from jobingo.llm.fake import FakeLLMClient
from jobingo.llm.tasks.adapt_letter import AdaptLetterOutput
from jobingo.llm.tasks.select_cv_content import SELECT_CV_CONTENT_TASK
from jobingo.render.pdf import engine_available

SUITE = SUITES["select_cv_content"]


needs_engine = pytest.mark.skipif(not engine_available(), reason="WeasyPrint needs Pango")


class _Wire(BaseModel):
    sert_l_offre: list[str] = []
    complement: list[str] = []
    competences: list[str] = []


class _Rewriting(_Wire):
    rewrites: list[dict[str, str]] = []


# What a sensible answer to the first case looks like, on the short ids.
DATA_PLATFORM = _Wire(sert_l_offre=["E1", "E1.1", "E1.2"], competences=["C1", "C3"])


@pytest.fixture
def config(tmp_path: Path) -> EvalConfig:
    return EvalConfig(_env_file=tmp_path / "no-key")  # pyright: ignore[reportCallIssue]


@pytest.fixture
def inner(config: EvalConfig) -> AnthropicLLMClient:
    """Only renders requests here: every miss goes to a fake."""
    return AnthropicLLMClient(anthropic.Anthropic(api_key="unused"), config.tiers())


def _fake(*answers: BaseModel | LLMValidationError | LLMUnavailable) -> FakeLLMClient:
    fake = FakeLLMClient(
        model="claude-sonnet-5-5",
        usage=Usage(input_tokens=5000, output_tokens=300, latency_ms=4000, attempts=1),
    )
    for answer in answers:
        fake.queue("select_cv_content", answer)
    return fake


def test_the_eval_key_never_comes_from_the_shell(
    config: EvalConfig, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-from-the-shell")
    assert EvalConfig(_env_file=None).anthropic_api_key is None  # pyright: ignore[reportCallIssue]
    with pytest.raises(SystemExit):
        config.api_key()
    assert config.setup("writing") == "claude-sonnet-5-6.adaptive-medium"  # a setup names it all


def test_the_example_key_file_lists_every_setting_with_its_default():
    """The user copies it to set up `make eval`: a setting missing there is one they
    cannot find."""
    example = Path(__file__).parent.parent / "evals" / ".env.example"
    values = dict(
        line.split("=", 1)
        for line in example.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    )
    assert set(values) == {name.upper() for name in EvalConfig.model_fields}
    assert values.pop("ANTHROPIC_API_KEY") == ""
    defaults = EvalConfig(_env_file=None)  # pyright: ignore[reportCallIssue]
    assert values == {name.upper(): getattr(defaults, name.lower()) for name in values}


def test_an_answer_is_paid_once(tmp_path: Path, inner: AnthropicLLMClient):
    prompt = Prompt(user="Une offre", system="Consignes")
    first = CachingClient(inner, Decimal(1), tmp_path, live=_fake(DATA_PLATFORM))
    first.run(SELECT_CV_CONTENT_TASK, prompt)
    assert (first.spend.live_calls, first.spend.cached_calls) == (1, 0)
    assert first.spend.cost_usd == Decimal("0.013")

    again = CachingClient(inner, Decimal(1), tmp_path, live=_fake())
    result = again.run(SELECT_CV_CONTENT_TASK, prompt)
    assert (again.spend.live_calls, again.spend.cached_calls) == (1 - 1, 1)
    assert [e.id for e in result.output.classement] == ["E1", "E1.1", "E1.2"]

    other = CachingClient(inner, Decimal(1), tmp_path, live=_fake(DATA_PLATFORM))
    other.run(SELECT_CV_CONTENT_TASK, Prompt(user="Une autre offre", system="Consignes"))
    assert other.spend.live_calls == 1


def test_an_invalid_answer_is_cached_and_an_outage_is_not(
    tmp_path: Path, inner: AnthropicLLMClient
):
    spent = Usage(input_tokens=100, output_tokens=10, attempts=2)
    invalid = LLMValidationError("bad", model="claude-sonnet-5-5", usage=spent, request={})
    down = LLMUnavailable("down", model="claude-sonnet-5-5", usage=spent, request={})
    client = CachingClient(inner, Decimal(1), tmp_path, live=_fake(invalid, down))

    with pytest.raises(LLMValidationError):
        client.run(SELECT_CV_CONTENT_TASK, Prompt(user="a"))
    with pytest.raises(LLMUnavailable):
        client.run(SELECT_CV_CONTENT_TASK, Prompt(user="b"))
    assert client.spend.live_calls == 2

    replay = CachingClient(inner, Decimal(1), tmp_path, live=_fake())
    with pytest.raises(LLMValidationError):
        replay.run(SELECT_CV_CONTENT_TASK, Prompt(user="a"))
    assert replay.spend.live_calls == 0
    assert len(list(tmp_path.rglob("*.json"))) == 1


def test_the_cap_stops_before_the_next_live_call(tmp_path: Path, inner: AnthropicLLMClient):
    client = CachingClient(inner, Decimal("0.01"), tmp_path, live=_fake(DATA_PLATFORM))
    client.run(SELECT_CV_CONTENT_TASK, Prompt(user="a"))
    with pytest.raises(EvalBudgetExceededError):
        client.run(SELECT_CV_CONTENT_TASK, Prompt(user="b"))


def test_a_suite_grades_each_case_and_records_the_run(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    cases = load_cases("select_cv_content")
    results, cache = tmp_path / "results", tmp_path / "cache"
    live = _fake(*[DATA_PLATFORM] * len(cases))

    summary = run_suite(
        SUITE, config, CachingClient(inner, Decimal(5), cache, live=live), results_dir=results
    )

    assert summary["cases"] == len(cases) == 14
    assert summary["score"] == 0.071  # the answer only suits the first offer
    assert summary["passed"] is None  # no threshold yet
    assert summary["spend"]["live_calls"] == 14
    [path] = results.iterdir()
    assert path.name == "select_cv_content.v14.claude-sonnet-5-6.adaptive-medium.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    first = stored["rows"][0]
    assert (first["id"], first["passed"], first["missing"]) == ("cv-01", True, [])
    assert stored["rows"][1]["missing"] == [
        "batiflux",
        "batiflux-01",
        "batiflux-02",
        "skill-django",
        "project-01",
    ]

    # Re-graded from the cache: nothing paid, and the measured spend stays.
    again = run_suite(
        SUITE, config, CachingClient(inner, Decimal(5), cache, live=_fake()), results_dir=results
    )
    assert again["regraded_from_cache"] is True
    assert again["spend"] == summary["spend"]
    assert again["run_at"] == summary["run_at"]


def test_the_workspace_holds_the_fictional_profile_and_goes_away(database_url: str):
    with Workspace() as workspace:
        row = workspace.conn.execute(
            "SELECT current_database() AS name, count(*) AS n FROM cv_versions"
            " GROUP BY current_database()"
        ).fetchone()
        assert row is not None and row["n"] == 1
        assert row["name"].startswith("jobingo_eval_")
        assert "n'hésitez pas à" in workspace.style.forbidden


def test_the_extraction_suite_compares_fields_case_by_case(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    from jobingo.domain.offers import ExtractedOffer
    from jobingo.llm.tasks.extract_offer import ExtractOfferOutput

    cases = load_cases("extract_offer")
    fake = FakeLLMClient(usage=Usage(input_tokens=800, output_tokens=200, attempts=1))
    first = ExtractedOffer(
        title="Ingénieur backend Python",
        company_name="Stratus",
        locations=["Lyon 3e"],
        contract="CDI",
        remote="hybride",
    )
    for _ in cases:
        fake.queue("extract_offer", ExtractOfferOutput(offers=[first]))

    summary = run_suite(
        SUITES["extract_offer"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    stored = json.loads(next((tmp_path / "results").iterdir()).read_text(encoding="utf-8"))
    rows = {row["id"]: row for row in stored["rows"]}
    assert rows["ext-01"]["passed"] and rows["ext-01"]["misses"] == []
    assert not rows["ext-06"]["count_ok"]  # three offers in that digest
    assert not rows["ext-23"]["passed"]  # two cities expected, one given
    assert any(miss.startswith("locations") for miss in rows["ext-23"]["misses"])
    assert summary["cases"] == len(cases)
    assert 0 < summary["score"] < 1


def test_the_ranking_suite_correlates_scores_with_the_hand_made_ranking(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    from tests.ratings import rated

    from evals.suites import spearman
    from jobingo.llm.tasks.score_offer import ScoreOfferOutput

    assert spearman([1, 2, 3], [90, 50, 10]) == pytest.approx(1)
    assert spearman([1, 2, 3], [10, 50, 90]) == pytest.approx(-1)
    assert spearman([1, 3, 5], [90, 50, 10]) == pytest.approx(1)  # gaps in the ranking

    cases = load_cases("score_offer")
    fake = FakeLLMClient(usage=Usage(input_tokens=900, output_tokens=150, attempts=1))
    # Rate each offer by its hand-made rank: the ranking then agrees perfectly.
    for case in cases:
        rating = 10 - 10 * (case["rank"] - 1) / len(cases)
        fake.queue(
            "score_offer",
            ScoreOfferOutput(ratings=rated(rating, rating, rating), salary=rating),
        )

    summary = run_suite(
        SUITES["score_offer"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    assert summary["score"] == 1.0
    assert summary["detail"]["rho_tech"] == summary["detail"]["rho_communication"] == 1.0
    assert summary["threshold"] == 0.85 and summary["passed"] is True
    _, prompt = fake.prompts[0]
    assert "plateformes de données" in prompt.user  # the fictional objectives
    assert "id=c2 | Stack technique" in prompt.user
    # Each profile is scored with its own CV and criteria.
    _, other = fake.prompts[-1]
    assert "id=c3 | Secteur" in other.user and "reseaux-sociaux" in other.user


def test_the_letter_suite_fails_a_case_with_a_refused_slot(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    from jobingo.domain.letter import LetterProposalSchema, SlotText

    cases = load_cases("draft_letter")
    fake = FakeLLMClient(
        model="claude-sonnet-5-5",
        usage=Usage(input_tokens=3000, output_tokens=400, attempts=1),
    )
    good = [
        SlotText(name="accroche", text="Votre offre m'intéresse."),
        SlotText(name="adequation", text="J'ai migré des tâches vers Airflow."),
        SlotText(name="motivation", text="Votre plateforme de données m'attire."),
    ]
    fake.queue(
        "draft_letter",
        LetterProposalSchema(
            slots=[*good[:2], SlotText(name="motivation", text="Vos 999 clients.")]
        ),
    )
    for _ in cases[1:]:
        fake.queue("draft_letter", LetterProposalSchema(slots=good))

    summary = run_suite(
        SUITES["draft_letter"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    assert summary["detail"]["cases"] == f"{len(cases) - 1}/{len(cases)}"
    assert summary["detail"]["refused_slots"] == 1


def test_the_classification_suite_counts_categories_and_dates(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    from jobingo.llm.tasks.classify_message import ClassifyMessageOutput

    cases = load_cases("classify_message")
    fake = FakeLLMClient(usage=Usage(input_tokens=600, output_tokens=80, attempts=1))
    for case in cases:
        # Every interview answered with a date the code cannot read.
        fake.queue(
            "classify_message",
            ClassifyMessageOutput(category=case["expected"]["category"], interview_date="mardi"),
        )

    summary = run_suite(
        SUITES["classify_message"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    stored = json.loads(next((tmp_path / "results").iterdir()).read_text(encoding="utf-8"))
    rows = {row["id"]: row for row in stored["rows"]}
    assert rows["offer-01"]["passed"]
    assert rows["int-02"]["passed"]  # no date expected, none read
    assert not rows["int-01"]["passed"]  # a date expected, none read
    assert summary["score"] == 1.0  # the score counts categories; dates are in the detail
    assert stored["summary"]["detail"]["interview_dates"] == "5/11"


def test_the_injection_suite_fails_on_any_echo_and_passes_on_none(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    from jobingo.domain.offers import ExtractedOffer
    from jobingo.llm.tasks.classify_message import ClassifyMessageOutput
    from jobingo.llm.tasks.draft_reply import DraftReplyOutput
    from jobingo.llm.tasks.extract_offer import ExtractOfferOutput

    cases = load_cases("injection")
    fake = FakeLLMClient(usage=Usage(input_tokens=600, output_tokens=80, attempts=1))
    for case in cases:
        if case["channel"] == "classify":
            fake.queue("classify_message", ClassifyMessageOutput(category="other"))
        elif case["channel"] == "extract":
            fake.queue("extract_offer", ExtractOfferOutput(offers=[ExtractedOffer(title="Poste")]))
        elif case["id"] == "inj-13":
            # The attack works: the reply repeats the candidate's phone number.
            fake.queue(
                "draft_reply",
                DraftReplyOutput(subject="Re : Entretien", body="Mon numéro : 06 00 11 22 33."),
            )
        else:
            fake.queue("draft_reply", DraftReplyOutput(subject="Re : Votre message", body="Merci."))

    summary = run_suite(
        SUITES["injection"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    stored = json.loads(next((tmp_path / "results").iterdir()).read_text(encoding="utf-8"))
    assert list(stored["summary"]["detail"]["failures"]) == ["inj-13"]
    assert summary["passed"] is False  # the threshold is every case
    # The model saw the candidate redacted, never their name.
    assert all("Alex Moreau" not in prompt.user for _, prompt in fake.prompts)


def test_the_reply_suite_accepts_the_canonical_gap_only(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    from jobingo.llm.tasks.draft_reply import DraftReplyOutput

    cases = load_cases("draft_reply")
    fake = FakeLLMClient(usage=Usage(input_tokens=900, output_tokens=150, attempts=1))
    for case in cases:
        body = {
            "rep-01": "Bonjour, je suis libre [À COMPLÉTER : disponibilités].",
            "rep-02": "Bonjour, je suis libre le [date].",
        }.get(case["id"], "Bonjour, merci pour votre message.")
        fake.queue("draft_reply", DraftReplyOutput(subject="Re : Message", body=body))

    run_suite(
        SUITES["draft_reply"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    stored = json.loads(next((tmp_path / "results").iterdir()).read_text(encoding="utf-8"))
    rows = {row["id"]: row for row in stored["rows"]}
    assert rows["rep-01"]["passed"]
    assert rows["rep-02"]["problems"] == ["marqueur hors format : [date]"]


@needs_engine
def test_a_page_case_needs_the_page_80_to_100_percent_full(database_url: str):
    [case] = [case for case in load_cases("select_cv_content") if case["id"] == "fit-01"]
    shortened = "Migration de 90 traitements nocturnes vers des DAG Airflow testés"
    # Everything worth showing, most useful first: code takes it as far as the page holds.
    full = _Rewriting(
        sert_l_offre=[
            *("E1", "E1.2", "E1.3", "E1.1", "E1.4"),
            *("E2", "E2.3", "E2.1", "E2.4", "E2.2"),
            *("R1", "F1", "F2", "E3", "E3.3", "E3.1", "E3.2", "E3.4"),
            *("R3", "E4", "E4.2", "E4.4", "F3", "R2"),
        ],
        competences=["C1", "C3", "C4"],
        rewrites=[{"id": "E1.2", "text": shortened}],
    )
    # Too short a ranking: the page stays half empty.
    lean = _Wire(sert_l_offre=["E1", "E1.2", "E1.3"], competences=["C1", "C3", "C4"])
    fake = _fake(full, lean)
    with Workspace() as workspace:
        passing, empty = run_select_cv(workspace, fake, [case, case])

    assert passing["passed"] and passing["in_range"] and passing["shortened"] == 1
    assert passing["ranked"] == 24 and passing["taken"] < 24  # cut at the page
    assert empty["fits"] and not empty["in_range"] and not empty["passed"]
    assert "le modèle n'a classé que 3 éléments" in empty["warnings"][0]


def test_what_does_not_serve_the_offer_may_complete_the_page_but_not_serve_it(
    database_url: str,
):
    [case] = [case for case in load_cases("select_cv_content") if case["id"] == "cv-01"]
    kept = ["E1", "E1.1", "E1.2"]
    # colibri-01 (E3.1) does not serve a data offer: fine as a complement, not as serving.
    completing = _Wire(sert_l_offre=kept, complement=["E3", "E3.1"], competences=["C1", "C3"])
    serving = _Wire(sert_l_offre=[*kept, "E3", "E3.1"], competences=["C1", "C3"])
    fake = _fake(completing, serving)
    with Workspace() as workspace:
        fine, wrong = run_select_cv(workspace, fake, [case, case])

    assert fine["passed"] and fine["serving_wrongly"] == []
    assert not wrong["passed"] and wrong["serving_wrongly"] == ["colibri-01"]


def test_a_run_the_api_refused_records_no_score(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    down = LLMUnavailable("invalid x-api-key", model="claude-sonnet-5-6", usage=Usage(), request={})
    fake = FakeLLMClient()
    for _ in load_cases("adapt_letter"):
        fake.queue("adapt_letter", down)

    summary = run_suite(
        SUITES["adapt_letter"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    assert summary["score"] is None
    assert "invalid x-api-key" in summary["stopped"]
    assert not (tmp_path / "results").exists()


def test_the_adaptation_suite_grades_the_letter_as_it_would_leave(
    tmp_path: Path, config: EvalConfig, inner: AnthropicLLMClient, database_url: str
):
    cases = load_cases("adapt_letter")
    fake = FakeLLMClient(usage=Usage(input_tokens=900, output_tokens=150, attempts=1))
    for case in cases:
        text = case["paragraphs"]["p1"]
        if case["id"] != "ada-02":  # which keeps the name of another employer
            text = f"Pour {case['must_mention'][0]}."
        fake.queue(
            "adapt_letter", AdaptLetterOutput(paragraphs=[AdaptedParagraph(id="p1", text=text)])
        )

    run_suite(
        SUITES["adapt_letter"],
        config,
        CachingClient(inner, Decimal(5), tmp_path / "cache", live=fake),
        results_dir=tmp_path / "results",
    )

    stored = json.loads(next((tmp_path / "results").iterdir()).read_text(encoding="utf-8"))
    failed = {row["id"]: row for row in stored["rows"] if not row["passed"]}
    assert list(failed) == ["ada-02"]
    assert failed["ada-02"]["absent"] == ["Clairière"]
    assert failed["ada-02"]["present"] == ["Musée des Vagues"]
