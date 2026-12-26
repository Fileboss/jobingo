"""An offer's scores: the model rates each of the user's criteria from 0 to 10, and code
computes every score shown from those ratings and the user's weights, so a score is
always reproducible and explainable. There are two, never mixed: how well the job fits,
and the salary, which most offers do not state."""

import hashlib
import json
from datetime import datetime

from pydantic import BaseModel, Field

from jobingo.domain.objectives import Criterion, Objectives
from jobingo.domain.offers import Offer


class RatedCriterion(BaseModel):
    """A criterion as it was when the offer was scored, with the model's rating: a score
    keeps them, so it still explains itself once the objectives change."""

    label: str
    weight: float
    # None: the model left it unrated, and it does not count in the fit.
    rating: float | None = Field(default=None, ge=0, le=10)


def rate(criteria: list[Criterion], ratings: list[float | None]) -> list[RatedCriterion]:
    """The user's criteria, each with its rating, in the same order."""
    return [
        RatedCriterion(label=criterion.label, weight=criterion.weight, rating=rating)
        for criterion, rating in zip(criteria, ratings, strict=True)
    ]


def _weighted(pairs: list[tuple[float, float]]) -> int:
    total = sum(weight for _, weight in pairs)
    if total <= 0:
        return 0
    return max(0, min(100, round(10 * sum(v * w for v, w in pairs) / total)))


def fit_score(criteria: list[RatedCriterion]) -> int:
    """How well the job fits, on 0 to 100: the weighted average of the ratings of the
    user's criteria. It ranks the offers. The salary stays out: most offers state none,
    and an unknown salary must not bury an offer that fits."""
    return _weighted([(c.rating, c.weight) for c in criteria if c.rating is not None])


def salary_score(salary_rating: float, offer: Offer) -> int | None:
    """None when the offer states no salary: the rating is then a guess, and showing it
    as a score would hide that the salary is unknown."""
    if offer.salary_min is None and offer.salary_max is None:
        return None
    return max(0, min(100, round(salary_rating * 10)))


def objectives_hash(objectives: Objectives) -> str:
    """What the score depends on in the objectives: a change makes the score stale."""
    canonical = json.dumps(objectives.model_dump(mode="json"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


class OfferScore(BaseModel):
    id: int
    offer_id: int
    passed_filters: bool
    eliminated_by: list[str]
    unknown: list[str]
    # None when the filters eliminated the offer: no call was made.
    criteria: list[RatedCriterion] | None
    salary_rating: float | None
    fit_score: int | None
    salary_score: int | None
    summary: str
    strengths: list[str]
    gaps: list[str]
    llm_call_id: int | None
    created_at: datetime
    # The objectives or the CV changed since: scoring again may give another result.
    stale: bool = False


class ScoredOffer(Offer):
    # None: never scored.
    current_score: OfferScore | None
    # Its live application, if the user applied: adapted CVs and letters live there.
    application_id: int | None = None


class ScoringRun(BaseModel):
    """What a batch of scorings did. It stops at the first failed call: the next one
    would most likely fail the same way, and each one costs."""

    scored_ids: list[int]
    unscored_ids: list[int]
    error: str | None
