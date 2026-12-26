"""Job offers: what an extraction yields, how the same offer from two sources becomes one
row, and which URLs may become a link."""

import hashlib
import re
from datetime import datetime
from typing import Annotated, Literal, Self
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

# The vocabulary the objectives' filters are written in. Free text such as « CDD de
# 12 mois » would make a filter on a known value fail for the wrong reason.
type Contract = Literal["CDI", "CDD", "freelance", "stage", "alternance", "interim", ""]
type Remote = Literal["sur site", "hybride", "remote", ""]
type SalaryPeriod = Literal["an", "mois"]


def yearly(amount: int | None, period: SalaryPeriod) -> int | None:
    """What a stated amount comes to in a year: the one figure offers are compared on."""
    return amount * 12 if amount is not None and period == "mois" else amount


class ExtractedOffer(BaseModel):
    """One offer as `extract_offer` reads it from pasted text."""

    title: str
    company_name: str = ""
    # Every city the role can be based in: « Paris ou Toulouse » is two.
    locations: list[str] = []
    contract: Contract = ""
    remote: Remote = ""
    salary_min: int | None = None
    salary_max: int | None = None
    # What the amounts are for, as the offer states them.
    salary_period: SalaryPeriod = "an"
    url: str | None = None
    description_md: str = ""


type OfferState = Literal["new", "scored", "filtered"]
type OfferDecision = Literal["shortlisted", "dismissed"]


class Offer(BaseModel):
    id: int
    title: str
    company_name: str
    locations: list[str]
    contract: Contract
    remote: Remote
    salary_min: int | None
    salary_max: int | None
    # The two amounts are as stated, for this period: compare them through `yearly`.
    salary_period: SalaryPeriod
    url: str | None
    description_md: str
    # The extraction that created the offer, and the last one that completed it.
    llm_call_id: int | None
    # The alert it was read from, when it came by mail.
    message_id: int | None
    # Set by scoring: not scored yet, scored, or eliminated by the hard filters.
    state: OfferState
    # Set by the user only; scoring never changes it.
    decision: OfferDecision | None
    created_at: datetime
    updated_at: datetime


MAX_INTAKE_CHARS = 50_000


_Url = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


def _checked_url(url: str | None) -> str | None:
    if url and web_url(url) is None:
        raise ValueError("l'adresse de l'annonce doit commencer par http:// ou https://")
    return url or None


class OfferIntake(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_INTAKE_CHARS)
    # Where the user found the offer: a pasted text rarely holds its own address.
    url: Annotated[_Url | None, AfterValidator(_checked_url)] = None


_Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
_Salary = Annotated[int, Field(ge=0, le=10_000_000)]


class OfferEdit(BaseModel):
    """The user's correction of what the extraction read: every field, as the form
    shows it. The user's values replace the stored ones; a later source still only
    fills what is empty."""

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    company_name: _Line = ""
    locations: list[_Line] = Field(default=[], max_length=20)
    contract: Contract = ""
    remote: Remote = ""
    salary_min: _Salary | None = None
    salary_max: _Salary | None = None
    salary_period: SalaryPeriod = "an"
    url: Annotated[_Url | None, AfterValidator(_checked_url)] = None
    description_md: str = Field(default="", max_length=50_000)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_min > self.salary_max:
                raise ValueError("le salaire minimum dépasse le maximum")
        return self

    def cleaned_locations(self) -> list[str]:
        """Each city once, in the order given, without the empty ones."""
        kept: list[str] = []
        for place in self.locations:
            if place and _fold(place) not in {_fold(known) for known in kept}:
                kept.append(place)
        return kept


class IntakeResult(BaseModel):
    """The offers the text held: new ones, and known ones completed by it."""

    offers: list[Offer]
    merged_ids: list[int]
    llm_call_id: int
    # The user gave one address and the text held several offers: it went to none.
    url_ignored: bool = False
    # Offers stored but not scored, because a scoring call failed, and why.
    unscored_ids: list[int] = []
    scoring_error: str | None = None


_WEB_SCHEMES = ("http", "https")


def web_url(url: str | None) -> str | None:
    """`url` if it is an http(s) address, None otherwise.

    An offer's URL comes from text the user did not write, through the model, and is
    shown as a link: a `javascript:` URL would run script on the app's origin."""
    if not url:
        return None
    url = url.strip()
    if any(char.isspace() or ord(char) < 32 for char in url):
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    if parsed.scheme.lower() not in _WEB_SCHEMES or not parsed.netloc:
        return None
    return url


_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _fold(value: str) -> str:
    return _SLUG_RE.sub("-", value.strip().lower()).strip("-")


def dedup_key(company_name: str, title: str, locations: list[str]) -> str:
    """The same offer received twice, or through two channels, is one row. Only the first
    city counts: an alert that names one city and the full text that names two are the
    same offer."""
    location = locations[0] if locations else ""
    normalized = "|".join(_fold(value) for value in (company_name, title, location))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def unescaped(extracted: ExtractedOffer) -> ExtractedOffer:
    """The model read the text with `<` and `>` escaped and copies what it read: store
    what the offer actually says."""

    def plain(value: str) -> str:
        return value.replace("&lt;", "<").replace("&gt;", ">")

    updates: dict[str, object] = {
        name: plain(getattr(extracted, name))
        for name in ("title", "company_name", "description_md")
    }
    updates["locations"] = [plain(place) for place in extracted.locations]
    return extracted.model_copy(update=updates)


def merged_fields(existing: Offer, incoming: ExtractedOffer) -> dict[str, object]:
    """What a second source adds to a known offer. Fields are filled when empty, never
    overwritten, so a thin alert cannot erase a richer source. The description is the
    exception: the longer one wins, since pasting the full text is how a title-only
    alert gets completed. Cities are added, never removed."""
    updates: dict[str, object] = {}
    known = {_fold(place) for place in existing.locations}
    added = [place for place in incoming.locations if place.strip() and _fold(place) not in known]
    if added:
        updates["locations"] = [*existing.locations, *added]
    if not existing.contract and incoming.contract:
        updates["contract"] = incoming.contract
    if not existing.remote and incoming.remote:
        updates["remote"] = incoming.remote
    url = web_url(incoming.url)
    if existing.url is None and url:
        updates["url"] = url
    # The amounts and their period go together: a monthly amount never joins a yearly one.
    unknown = existing.salary_min is None and existing.salary_max is None
    if unknown and (incoming.salary_min is not None or incoming.salary_max is not None):
        updates["salary_period"] = incoming.salary_period
    if unknown or existing.salary_period == incoming.salary_period:
        if existing.salary_min is None and incoming.salary_min is not None:
            updates["salary_min"] = incoming.salary_min
        if existing.salary_max is None and incoming.salary_max is not None:
            updates["salary_max"] = incoming.salary_max
    if len(incoming.description_md.strip()) > len(existing.description_md.strip()):
        updates["description_md"] = incoming.description_md
    return updates
