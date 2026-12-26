from pydantic import BaseModel, Field

from jobingo.llm.client import Task, UntrustedText


class CriterionInput(BaseModel):
    """One of the user's criteria. The id is the criterion's place in the list, for the
    answer to name it back."""

    id: str
    label: str
    description: str = ""


class ScoreOfferInput(BaseModel):
    title: UntrustedText
    company_name: UntrustedText
    location: UntrustedText
    contract: str
    remote: str
    salary_min: int | None
    salary_max: int | None
    description_md: UntrustedText
    objectives_preferences: str
    profile_tags: list[str]
    criteria: list[CriterionInput]


class CriterionRating(BaseModel):
    id: str
    # None: the offer says nothing to judge the criterion by; code leaves it out of the fit.
    rating: float | None = Field(default=None, ge=0, le=10)


class ScoreOfferOutput(BaseModel):
    # One per criterion given; code matches them by id and ignores any other.
    ratings: list[CriterionRating]
    salary: float = Field(ge=0, le=10)
    strengths: list[str] = []
    gaps: list[str] = []
    summary: str = ""


SCORE_OFFER_TASK: Task[ScoreOfferInput, ScoreOfferOutput] = Task(
    name="score_offer",
    tier="fast",
    input_model=ScoreOfferInput,
    output_model=ScoreOfferOutput,
    user_template="score_offer.v3.md",
    prompt_version=3,
    max_tokens=1024,
)
