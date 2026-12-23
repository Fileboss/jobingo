"""Adapting the user's own paragraphs to an offer: what the model may change, checked by
code. A paragraph is a source here, unlike for a drafted letter: these are the user's words,
chosen for this letter. A refused proposal leaves them in place."""

from pydantic import BaseModel

from jobingo.domain.personal_data import CANDIDATE_PLACEHOLDER, find_personal_data
from jobingo.domain.text_checks import count_words, numbers_in, unsourced_proper_nouns


class AdaptedParagraph(BaseModel):
    id: str
    text: str


class Adaptation(BaseModel):
    """A proposal for one paragraph."""

    original: str
    proposed: str
    # Empty when the user may accept it.
    rejected_reason: str
    # Proper nouns its sources never mention: to check.
    unsourced_names: list[str]
    llm_call_id: int


def max_words(original: str) -> int:
    """Close to the user's length: a third more, or one sentence for a short paragraph."""
    words = count_words(original)
    return max(words + 25, round(words * 4 / 3))


def _rejection(original: str, proposed: str, sources: str) -> str:
    words, limit = count_words(proposed), max_words(original)
    if words > limit:
        return f"{words} mots, {limit} au plus pour rester proche de votre texte"
    known = numbers_in(sources)
    invented = [number for number in numbers_in(proposed) if number not in known]
    if invented:
        return f"chiffre absent des sources : {invented[0]}"
    if CANDIDATE_PLACEHOLDER in proposed:
        return "votre nom est masqué au modèle, qui ne peut pas le réécrire"
    if find_personal_data(proposed):
        return "elle contient une coordonnée"
    return ""


def check_adaptations(
    originals: dict[str, str], answer: list[AdaptedParagraph], sources: str, call_id: int
) -> dict[str, Adaptation]:
    """The proposals worth showing, by paragraph: an unknown id, a repeated one, an empty
    text and an unchanged paragraph are dropped. `sources` is what a fact may come from
    besides the paragraph itself."""
    checked: dict[str, Adaptation] = {}
    for item in answer:
        original = originals.get(item.id)
        # The model read `<` and `>` escaped, and copies what it read.
        proposed = item.text.strip().replace("&lt;", "<").replace("&gt;", ">")
        if original is None or item.id in checked or not proposed or proposed == original.strip():
            continue
        allowed = f"{original}\n{sources}"
        reason = _rejection(original, proposed, allowed)
        checked[item.id] = Adaptation(
            original=original,
            proposed=proposed,
            rejected_reason=reason,
            unsourced_names=[] if reason else unsourced_proper_nouns(proposed, allowed),
            llm_call_id=call_id,
        )
    return checked
