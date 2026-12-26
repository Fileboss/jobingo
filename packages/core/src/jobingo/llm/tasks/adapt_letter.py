from pydantic import BaseModel

from jobingo.domain.letter_adaptation import AdaptedParagraph
from jobingo.llm.client import Task, UntrustedText
from jobingo.llm.tasks.draft_letter import AchievementInput


class ParagraphInput(BaseModel):
    id: str
    text: UntrustedText
    max_words: int
    # False: there to be read with the others, not to be changed.
    adapt: bool = True


class AdaptLetterInput(BaseModel):
    offer_title: UntrustedText
    offer_company: UntrustedText
    offer_description: UntrustedText
    company_notes: UntrustedText = ""
    paragraphs: list[ParagraphInput]
    achievements: list[AchievementInput]


class AdaptLetterOutput(BaseModel):
    paragraphs: list[AdaptedParagraph]


ADAPT_LETTER_TASK: Task[AdaptLetterInput, AdaptLetterOutput] = Task(
    name="adapt_letter",
    tier="writing",
    input_model=AdaptLetterInput,
    output_model=AdaptLetterOutput,
    user_template="adapt_letter.v1.md",
    system_template="adapt_letter.v1.system.md",
    prompt_version=1,
    # The model's thinking counts in it, beside the answer.
    max_tokens=16000,
)
