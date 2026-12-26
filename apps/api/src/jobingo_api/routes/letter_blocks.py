from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Response
from fastapi.responses import JSONResponse

from jobingo.services import letter_blocks
from jobingo.services.letter_blocks import BlockOrder, LetterBlock, LetterBlockBody
from jobingo_api.deps import CurrentUser, DbConn
from jobingo_api.llm_errors import refused
from jobingo_api.schemas import Refused

router = APIRouter(prefix="/letter-blocks", tags=["letters"])

_REFUSED: dict[int | str, dict[str, Any]] = {
    409: {"model": Refused, "description": "A name already used, or contact details"}
}
_404: dict[int | str, dict[str, Any]] = {404: {"description": "No such block"}}


@router.get("")
def list_letter_blocks(user: CurrentUser, conn: DbConn) -> list[LetterBlock]:
    """In the user's order."""
    return letter_blocks.list_blocks(conn, user.id)


@router.post("", response_model=LetterBlock, status_code=201, responses=_REFUSED)
def create_letter_block(
    body: Annotated[LetterBlockBody, Body()], user: CurrentUser, conn: DbConn
) -> LetterBlock | JSONResponse:
    """A paragraph to reuse. The model may read it, so contact details are refused."""
    try:
        return letter_blocks.create_block(conn, user.id, body)
    except letter_blocks.BlockRefusedError as error:
        return refused(409, str(error))


@router.put("/order")
def order_letter_blocks(
    body: Annotated[BlockOrder, Body()], user: CurrentUser, conn: DbConn
) -> list[LetterBlock]:
    return letter_blocks.order_blocks(conn, user.id, body.ids)


@router.put("/{block_id}", response_model=LetterBlock, responses={**_REFUSED, **_404})
def update_letter_block(
    block_id: int, body: Annotated[LetterBlockBody, Body()], user: CurrentUser, conn: DbConn
) -> LetterBlock | JSONResponse:
    """Letters already made from the block do not change."""
    try:
        block = letter_blocks.update_block(conn, user.id, block_id, body)
    except letter_blocks.BlockRefusedError as error:
        return refused(409, str(error))
    if block is None:
        raise HTTPException(status_code=404, detail="Bloc introuvable")
    return block


@router.delete("/{block_id}", status_code=204, responses=_404)
def delete_letter_block(block_id: int, user: CurrentUser, conn: DbConn) -> Response:
    if not letter_blocks.delete_block(conn, user.id, block_id):
        raise HTTPException(status_code=404, detail="Bloc introuvable")
    return Response(status_code=204)
