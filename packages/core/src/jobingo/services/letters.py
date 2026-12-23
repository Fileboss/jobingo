"""Cover letters: a list of paragraphs the user composes, from their blocks, by hand, or from
three passages the model drafts and code checks. The identity is put back at render time."""

import logging
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from jobingo.db import Conn
from jobingo.domain.letter import (
    SLOT_TITLES,
    LetterDraft,
    LetterParagraph,
    LetterSources,
    build_letter_draft,
    letter_problems,
)
from jobingo.domain.letter_adaptation import Adaptation, check_adaptations, max_words
from jobingo.domain.personal_data import find_personal_data
from jobingo.domain.profile import parse_cv_markdown
from jobingo.domain.style import StyleGuide
from jobingo.domain.text import fold
from jobingo.domain.text_checks import count_words
from jobingo.llm.client import LLMClient
from jobingo.llm.journal import Budget, run_task
from jobingo.llm.tasks.adapt_letter import ADAPT_LETTER_TASK, AdaptLetterInput, ParagraphInput
from jobingo.llm.tasks.draft_letter import (
    DRAFT_LETTER_TASK,
    AchievementInput,
    DraftLetterInput,
    LetterSlotInput,
)
from jobingo.logs import event
from jobingo.render.letter import letter_subject, letter_text, load_letter_manifest, render_letter
from jobingo.render.pdf import PdfEngineUnavailable
from jobingo.services.cv import load_cv
from jobingo.services.cv_drafts import list_drafts, load_draft
from jobingo.services.identity import load_identity, redaction_values
from jobingo.services.letter_blocks import tone_reference
from jobingo.services.offers import get_offer

log = logging.getLogger(__name__)


class LetterNotPossibleError(Exception):
    """Nothing to write from, or contact details in the CV. Shown to the user."""


class LetterRenderError(Exception):
    """The PDF could not be produced. Shown to the user."""


class ParagraphView(LetterParagraph):
    words: int
    # For a passage the model drafted: its text, and what the checks said of it.
    proposed: str
    rejected_reason: str
    unsourced_names: list[str]
    # What the model proposes to adapt it to the offer, until the user decides.
    adaptation: Adaptation | None


class LetterSummary(BaseModel):
    id: int
    application_id: int
    llm_call_id: int | None
    created_at: datetime
    updated_at: datetime


class LetterView(LetterSummary):
    application_title: str
    company_name: str
    recipient: str
    # The offer the letter answers, to read beside it: empty for a spontaneous application.
    offer_description: str
    offer_url: str | None
    paragraphs: list[ParagraphView]
    cited_ids: list[str]
    warnings: list[str]
    # What keeps the letter from being downloaded.
    problems: list[str]
    max_pages: int


class LetterContent(BaseModel):
    paragraphs: list[LetterParagraph] = Field(max_length=30)
    recipient: str = Field(default="", max_length=300)

    @field_validator("paragraphs")
    @classmethod
    def _distinct_ids(cls, paragraphs: list[LetterParagraph]) -> list[LetterParagraph]:
        if len({paragraph.id for paragraph in paragraphs}) != len(paragraphs):
            raise ValueError("deux paragraphes ont le même identifiant")
        return paragraphs


class LetterText(BaseModel):
    """The whole letter to paste into an e-mail."""

    subject: str
    body: str


@dataclass(frozen=True)
class LetterPdf:
    pdf: bytes
    pages: int
    filename: str


def set_company_notes(conn: Conn, user_id: int, application_id: int, notes: str) -> bool:
    return bool(
        conn.execute(
            "UPDATE applications SET company_notes = %s, updated_at = now()"
            " WHERE user_id = %s AND id = %s AND deleted_at IS NULL",
            (notes.strip(), user_id, application_id),
        ).rowcount
    )


def _application(conn: Conn, user_id: int, application_id: int) -> dict[str, Any] | None:
    return conn.execute(
        "SELECT id, offer_id, title, company_name, company_notes FROM applications"
        " WHERE user_id = %s AND id = %s AND deleted_at IS NULL",
        (user_id, application_id),
    ).fetchone()


def _achievements(conn: Conn, user_id: int, application_id: int) -> list[AchievementInput]:
    """What the letter may draw on: the CV adapted for this application as the user
    settled it, or else the whole CV."""
    if drafts := list_drafts(conn, user_id, application_id):
        draft = load_draft(conn, user_id, drafts[0].id)
        if draft is not None:
            kept = [b for e in draft.experiences for b in [e, *e.bullets] if b.kept]
            kept += [item for item in [*draft.formation, *draft.competences] if item.kept]
            return [AchievementInput(id=item.id, text=item.text) for item in kept]
    stored = load_cv(conn, user_id, "fr")
    profile = parse_cv_markdown(stored.content if stored else "")
    return [
        AchievementInput(id=item.id, text=item.text)
        for item in profile.items
        if item.kind in ("experience", "bullet", "formation", "skill")
    ]


def propose_letter(
    conn: Conn, client: LLMClient, budget: Budget, user_id: int, application_id: int
) -> LetterView | None:
    """One call for every slot, then the checks. None: no such application. Raises
    `LetterNotPossibleError` before any call, and what `run_task` raises."""
    application = _application(conn, user_id, application_id)
    if application is None:
        return None
    stored = load_cv(conn, user_id, "fr")
    if stored is not None and find_personal_data(stored.content):
        raise LetterNotPossibleError(
            "Votre CV contient des coordonnées. Retirez-les dans « Mon CV » : elles vont "
            "dans l'identité, que le modèle ne lit jamais."
        )
    achievements = _achievements(conn, user_id, application_id)
    if not achievements:
        raise LetterNotPossibleError("Votre CV est vide : remplissez-le avant la lettre.")

    offer = get_offer(conn, user_id, application["offer_id"]) if application["offer_id"] else None
    title = offer.title if offer else application["title"]
    company = offer.company_name if offer else application["company_name"]
    description = offer.description_md if offer else ""
    notes = application["company_notes"]
    manifest = load_letter_manifest()
    style = StyleGuide()
    reference = tone_reference(conn, user_id)

    proposal, call_id = run_task(
        conn,
        client,
        budget,
        user_id,
        DRAFT_LETTER_TASK,
        DraftLetterInput(
            lang="fr",
            offer_title=title,
            offer_company=company,
            offer_description=description,
            company_notes=notes,
            template_name=manifest.name,
            slots=[
                LetterSlotInput(name=s.name, max_words=s.max_words, sources=s.sources)
                for s in manifest.slots
            ],
            achievements=achievements,
            reference_letter=reference,
        ),
        redaction_values=redaction_values(conn, user_id),
    )
    # The checks read the texts as the user sees them, not the redacted copies sent.
    sources = LetterSources(
        realisations="\n".join(item.text for item in achievements),
        offre=f"{title}\n{company}\n{description}",
        notes_entreprise=notes,
    )
    draft = build_letter_draft(
        proposal,
        manifest,
        sources,
        style,
        known_ids={item.id for item in achievements},
        reference=reference,
    )
    row = conn.execute(
        """
        INSERT INTO letters (user_id, application_id, template, recipient, proposal,
            paragraphs, llm_call_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id
        """,
        (
            user_id,
            application_id,
            manifest.name,
            company,
            Jsonb(draft.model_dump(mode="json")),
            Jsonb(
                [
                    {"id": s.name, "name": SLOT_TITLES.get(s.name, s.name), "text": s.text}
                    for s in draft.slots
                ]
            ),
            call_id,
        ),
    ).fetchone()
    assert row is not None
    event(
        log,
        "letter.proposed",
        user_id=user_id,
        llm_call_id=call_id,
        letter_id=row["id"],
        application_id=application_id,
        refused=[slot.name for slot in draft.slots if slot.rejected_reason],
        unsourced=sum(len(slot.unsourced_names) for slot in draft.slots),
        warnings=len(draft.warnings),
    )
    return get_letter(conn, user_id, row["id"])


def compose_letter(conn: Conn, user_id: int, application_id: int) -> LetterView | None:
    """An empty letter, for the user to compose, with no model call. None: no such
    application."""
    application = _application(conn, user_id, application_id)
    if application is None:
        return None
    row = conn.execute(
        "INSERT INTO letters (user_id, application_id, template, recipient, paragraphs)"
        " VALUES (%s, %s, %s, %s, '[]') RETURNING id",
        (user_id, application_id, load_letter_manifest().name, application["company_name"]),
    ).fetchone()
    assert row is not None
    event(
        log,
        "letter.composed",
        user_id=user_id,
        letter_id=row["id"],
        application_id=application_id,
    )
    return get_letter(conn, user_id, row["id"])


_COLUMNS = """
    l.id, l.application_id, l.recipient, l.proposal, l.paragraphs, l.adaptations,
    l.llm_call_id, l.created_at, l.updated_at, a.title AS application_title, a.company_name,
    o.url AS offer_url, COALESCE(o.description_md, '') AS offer_description
"""


def list_letters(conn: Conn, user_id: int, application_id: int) -> list[LetterSummary]:
    rows = conn.execute(
        "SELECT id, application_id, llm_call_id, created_at, updated_at FROM letters"
        " WHERE user_id = %s AND application_id = %s ORDER BY created_at DESC, id DESC",
        (user_id, application_id),
    )
    return [LetterSummary.model_validate(row) for row in rows]


def delete_letter(conn: Conn, user_id: int, letter_id: int) -> bool:
    """Erased: a send that attached it froze its PDF in `documents`, and the model call
    stays in the journal."""
    deleted = conn.execute(
        "DELETE FROM letters WHERE user_id = %s AND id = %s", (user_id, letter_id)
    ).rowcount
    if deleted:
        event(log, "letter.deleted", user_id=user_id, letter_id=letter_id)
    return bool(deleted)


def get_letter(conn: Conn, user_id: int, letter_id: int) -> LetterView | None:
    row = conn.execute(
        f"""
        SELECT {_COLUMNS} FROM letters l JOIN applications a ON a.id = l.application_id
        LEFT JOIN offers o ON o.id = a.offer_id AND o.user_id = l.user_id
        WHERE l.user_id = %s AND l.id = %s AND a.deleted_at IS NULL
        """,  # nosec B608
        (user_id, letter_id),
    ).fetchone()
    if row is None:
        return None
    draft = (
        LetterDraft.model_validate(row["proposal"])
        if row["proposal"]
        else LetterDraft(slots=[], cited_ids=[], warnings=[])
    )
    slots = {slot.name: slot for slot in draft.slots}
    stored = [LetterParagraph.model_validate(paragraph) for paragraph in row["paragraphs"]]
    adaptations = {k: Adaptation.model_validate(v) for k, v in row["adaptations"].items()}
    paragraphs: list[ParagraphView] = []
    for paragraph in stored:
        slot = slots.get(paragraph.id)
        # Made for another text once the user has edited the paragraph: then not shown.
        adaptation = adaptations.get(paragraph.id)
        if adaptation is not None and adaptation.original != paragraph.text:
            adaptation = None
        paragraphs.append(
            ParagraphView(
                **paragraph.model_dump(),
                words=count_words(paragraph.text),
                proposed=slot.proposed if slot else "",
                rejected_reason=slot.rejected_reason if slot else "",
                unsourced_names=slot.unsourced_names if slot else [],
                adaptation=adaptation,
            )
        )
    return LetterView(
        id=row["id"],
        application_id=row["application_id"],
        llm_call_id=row["llm_call_id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        application_title=row["application_title"],
        company_name=row["company_name"],
        recipient=row["recipient"],
        offer_description=row["offer_description"],
        offer_url=row["offer_url"],
        paragraphs=paragraphs,
        cited_ids=draft.cited_ids,
        warnings=draft.warnings,
        problems=letter_problems(stored),
        max_pages=load_letter_manifest().max_pages,
    )


def save_content(
    conn: Conn, user_id: int, letter_id: int, body: LetterContent
) -> LetterView | None:
    paragraphs = [
        paragraph.model_copy(update={"text": paragraph.text.strip()}).model_dump()
        for paragraph in body.paragraphs
    ]
    updated = conn.execute(
        "UPDATE letters SET paragraphs = %s, recipient = %s, updated_at = now()"
        " WHERE user_id = %s AND id = %s",
        (Jsonb(paragraphs), body.recipient.strip(), user_id, letter_id),
    ).rowcount
    return get_letter(conn, user_id, letter_id) if updated else None


def _sources(conn: Conn, user_id: int, application: dict[str, Any]) -> tuple[str, str, str]:
    """The role, the company and the posting a letter answers. A spontaneous application
    has no posting."""
    offer = get_offer(conn, user_id, application["offer_id"]) if application["offer_id"] else None
    if offer is None:
        return application["title"], application["company_name"], ""
    return offer.title, offer.company_name, offer.description_md


def adapt_letter(
    conn: Conn,
    client: LLMClient,
    budget: Budget,
    user_id: int,
    letter_id: int,
    paragraph_ids: list[str] | None = None,
) -> LetterView | None:
    """One call that proposes a text for each paragraph, or for `paragraph_ids`. The letter
    itself does not change: the user takes each proposal or not. None: no such letter.
    Raises `LetterNotPossibleError` before any call, and what `run_task` raises."""
    letter = get_letter(conn, user_id, letter_id)
    if letter is None:
        return None
    application = _application(conn, user_id, letter.application_id)
    assert application is not None
    written = [p for p in letter.paragraphs if p.text.strip()]
    originals = {
        p.id: p.text for p in written if paragraph_ids is None or p.id in set(paragraph_ids)
    }
    if not originals:
        raise LetterNotPossibleError("Il n'y a pas encore de texte à adapter dans cette lettre.")
    for paragraph in written:
        if find_personal_data(paragraph.text):
            raise LetterNotPossibleError(
                f"« {paragraph.name} » contient une adresse e-mail, un téléphone ou un lien. "
                "Retirez-le : le modèle lit la lettre, et vos coordonnées sont ajoutées par le "
                "code."
            )
    achievements = [
        item
        for item in _achievements(conn, user_id, letter.application_id)
        if not find_personal_data(item.text)
    ]
    title, company, description = _sources(conn, user_id, application)
    notes = application["company_notes"]
    output, call_id = run_task(
        conn,
        client,
        budget,
        user_id,
        ADAPT_LETTER_TASK,
        AdaptLetterInput(
            offer_title=title,
            offer_company=company,
            offer_description=description,
            company_notes=notes,
            paragraphs=[
                ParagraphInput(
                    id=p.id, text=p.text, max_words=max_words(p.text), adapt=p.id in originals
                )
                for p in written
            ],
            achievements=achievements,
        ),
        redaction_values=redaction_values(conn, user_id),
    )
    cv = "\n".join(item.text for item in achievements)
    others = "\n".join(p.text for p in written)
    adaptations = check_adaptations(
        originals,
        output.paragraphs,
        f"{cv}\n{others}\n{title}\n{company}\n{description}\n{notes}",
        call_id,
    )
    # A paragraph adapted again loses its former proposal, the others keep theirs.
    conn.execute(
        "UPDATE letters SET adaptations = (adaptations - %s::text[]) || %s"
        " WHERE user_id = %s AND id = %s",
        (
            list(originals),
            Jsonb({key: a.model_dump(mode="json") for key, a in adaptations.items()}),
            user_id,
            letter_id,
        ),
    )
    event(
        log,
        "letter.adapted",
        user_id=user_id,
        llm_call_id=call_id,
        letter_id=letter_id,
        asked=len(originals),
        proposed=len(adaptations),
        refused=sum(bool(a.rejected_reason) for a in adaptations.values()),
        unsourced=sum(len(a.unsourced_names) for a in adaptations.values()),
    )
    return get_letter(conn, user_id, letter_id)


def settle_adaptation(
    conn: Conn, user_id: int, letter_id: int, paragraph: str, accepted: bool
) -> bool:
    """The user's decision on a proposal, which goes away. The text itself is saved with the
    letter's content. False: no such proposal."""
    row = conn.execute(
        "SELECT adaptations -> %s ->> 'llm_call_id' AS call_id FROM letters"
        " WHERE user_id = %s AND id = %s FOR UPDATE",
        (paragraph, user_id, letter_id),
    ).fetchone()
    if row is None or row["call_id"] is None:
        return False
    conn.execute(
        "UPDATE letters SET adaptations = adaptations - %s WHERE user_id = %s AND id = %s",
        (paragraph, user_id, letter_id),
    )
    event(
        log,
        "letter.adaptation_settled",
        user_id=user_id,
        llm_call_id=int(row["call_id"]),
        letter_id=letter_id,
        accepted=accepted,
    )
    return True


def _filename(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-")
    return f"lettre-{slug}.pdf" if slug else "lettre.pdf"


def _offer_title(conn: Conn, user_id: int, letter: LetterView) -> str:
    application = _application(conn, user_id, letter.application_id)
    assert application is not None
    offer = get_offer(conn, user_id, application["offer_id"]) if application["offer_id"] else None
    return offer.title if offer else letter.application_title


def as_text(conn: Conn, user_id: int, letter_id: int) -> LetterText | None:
    """None: no such letter. The identity joins here, as in the PDF."""
    letter = get_letter(conn, user_id, letter_id)
    if letter is None:
        return None
    subject = letter_subject(_offer_title(conn, user_id, letter))
    texts = [paragraph.text for paragraph in letter.paragraphs]
    return LetterText(
        subject=subject[0].upper() + subject[1:],
        body=letter_text(texts, load_identity(conn, user_id)),
    )


def render(conn: Conn, user_id: int, letter_id: int, day: date | None = None) -> LetterPdf | None:
    """None: no such letter. Raises `LetterRenderError`. Logs carry no message from the
    render, which could quote the letter."""
    letter = get_letter(conn, user_id, letter_id)
    if letter is None:
        return None
    offer_title = _offer_title(conn, user_id, letter)
    identity = load_identity(conn, user_id)
    try:
        rendered = render_letter(
            [paragraph.text for paragraph in letter.paragraphs],
            identity,
            offer_title=offer_title,
            recipient=letter.recipient,
            day=day or date.today(),
        )
    except PdfEngineUnavailable as error:
        log.error("Letter render: the PDF engine is unavailable")
        raise LetterRenderError(str(error)) from None
    except Exception as error:
        log.error("Letter render failed: %s", type(error).__name__)
        raise LetterRenderError("Le PDF n'a pas pu être produit.") from None
    return LetterPdf(pdf=rendered.pdf, pages=rendered.pages, filename=_filename(identity.name))
