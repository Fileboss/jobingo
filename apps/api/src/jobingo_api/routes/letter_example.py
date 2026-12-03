from typing import Annotated

from fastapi import APIRouter, Body
from fastapi.responses import JSONResponse

from jobingo.services import letter_example
from jobingo.services.letter_example import LetterExample, LetterExampleBody
from jobingo_api.deps import CurrentUser, DbConn
from jobingo_api.llm_errors import refused
from jobingo_api.schemas import Refused

router = APIRouter(prefix="/letter-example", tags=["letters"])


@router.get("")
def get_letter_example(user: CurrentUser, conn: DbConn) -> LetterExample:
    """Never saved is an empty text."""
    return letter_example.load_letter_example(conn, user.id)


@router.put(
    "",
    response_model=LetterExample,
    responses={422: {"model": Refused, "description": "Contact details in the text"}},
)
def save_letter_example(
    body: Annotated[LetterExampleBody, Body()], user: CurrentUser, conn: DbConn
) -> LetterExample | JSONResponse:
    """The letter the model reads for its tone when it drafts a new one. An empty text
    removes it; a text with contact details is refused, since the model reads it."""
    try:
        return letter_example.save_letter_example(conn, user.id, body.text)
    except letter_example.LetterExampleRefusedError as error:
        return refused(422, str(error))
