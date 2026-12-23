"""What the user is looking for. The hard filters and the weights are applied by code;
the criteria and the preferences are text the model reads to rate an offer."""

import math
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from jobingo.domain.offers import Contract, Offer, Remote, yearly
from jobingo.domain.places import distance_km
from jobingo.domain.text import fold

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Weight = Annotated[float, Field(ge=0, le=5)]


class HardFilters(BaseModel):
    """An empty list or a None filters nothing."""

    contracts: list[Contract] = Field(default=[], max_length=10)
    remote: list[Remote] = Field(default=[], max_length=10)
    # A town stands for what is around it, within `radius_km`; a region or a department
    # for all its towns.
    locations: list[Term] = Field(default=[], max_length=30)
    radius_km: int = Field(default=30, ge=0, le=200)
    salary_min_eur: int | None = Field(default=None, ge=0, le=1_000_000)
    # Matched in the title and the description.
    excluded_keywords: list[Term] = Field(default=[], max_length=50)
    excluded_companies: list[Term] = Field(default=[], max_length=50)


class Criterion(BaseModel):
    """One thing the user wants an offer judged on. The model rates it from 0 to 10;
    its weight says how much the rating counts in the fit, and 0 makes it not count."""

    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    # What the criterion judges, in the user's words: the model reads it.
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    weight: Weight = 1


MAX_CRITERIA = 6

# The former three criteria, which suit a developer: existing objectives keep them.
DEFAULT_CRITERIA = [
    Criterion(label="Mission", description="ce que le poste fait faire"),
    Criterion(label="Stack technique", description="les outils et langages"),
    Criterion(label="Culture", description="l'équipe et ses pratiques"),
]


class Objectives(BaseModel):
    hard_filters: HardFilters = HardFilters()
    criteria: list[Criterion] = Field(
        default_factory=lambda: [c.model_copy() for c in DEFAULT_CRITERIA],
        min_length=1,
        max_length=MAX_CRITERIA,
    )
    preferences: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def _distinct_criteria(self) -> Self:
        labels = [_norm(criterion.label) for criterion in self.criteria]
        if len(set(labels)) != len(labels):
            raise ValueError("deux critères portent le même nom")
        return self


class FilterResult(BaseModel):
    passed: bool
    # Why the offer is eliminated, in French for the screen.
    eliminated_by: list[str]
    # What a filter could not check because the offer does not say: never eliminating.
    unknown: list[str]


def _norm(value: str) -> str:
    return " ".join(fold(value).split())


def _place_problem(cities: list[str], filters: HardFilters) -> str | None:
    """Why none of the offer's cities suits, or None. One accepted city is enough: « Paris
    ou Toulouse » passes « Toulouse ». A place the table does not know, abroad for instance,
    is compared as text, which also keeps « Lyon 3e » for « Lyon »."""
    nearest = (math.inf, "")
    for place in filters.locations:
        for city in cities:
            if _norm(place) in _norm(city):
                return None
            distance = distance_km(place, city)
            if distance is None:
                continue
            if distance <= filters.radius_km:
                return None
            nearest = min(nearest, (distance, place))
    reason = f"lieu non retenu : {', '.join(cities)}"
    if nearest[0] < math.inf:
        reason += f" (à {round(nearest[0])} km de {nearest[1]})"
    return reason


def apply_hard_filters(offer: Offer, filters: HardFilters) -> FilterResult:
    """A filter eliminates only on a known value that fails it. An offer that does not
    state its contract is not dropped by a contract filter, it is flagged: an alert
    carries little more than a title, and eliminating on « unknown » would discard a
    whole channel. Comparisons ignore case and accents."""
    eliminated: list[str] = []
    unknown: list[str] = []

    if filters.contracts:
        if not offer.contract:
            unknown.append("contrat")
        elif offer.contract not in filters.contracts:
            eliminated.append(f"contrat non retenu : {offer.contract}")

    if filters.remote:
        if not offer.remote:
            unknown.append("télétravail")
        elif offer.remote not in filters.remote:
            eliminated.append(f"télétravail non retenu : {offer.remote}")

    if filters.locations:
        cities = [city for city in offer.locations if city.strip()]
        if not cities:
            unknown.append("lieu")
        elif problem := _place_problem(cities, filters):
            eliminated.append(problem)

    if filters.salary_min_eur is not None:
        # The top of the range: an offer that may reach the minimum stays.
        top = offer.salary_max if offer.salary_max is not None else offer.salary_min
        stated = yearly(top, offer.salary_period)
        if stated is None:
            unknown.append("salaire")
        elif stated < filters.salary_min_eur:
            minimum = f"{filters.salary_min_eur:,}".replace(",", "\u202f")
            eliminated.append(f"salaire sous {minimum} €")

    text = _norm(f"{offer.title}\n{offer.description_md}")
    for keyword in filters.excluded_keywords:
        if _norm(keyword) in text:
            eliminated.append(f"mot-clé exclu : {keyword}")

    for company in filters.excluded_companies:
        if offer.company_name and _norm(company) == _norm(offer.company_name):
            eliminated.append(f"entreprise exclue : {company}")

    return FilterResult(passed=not eliminated, eliminated_by=eliminated, unknown=unknown)
