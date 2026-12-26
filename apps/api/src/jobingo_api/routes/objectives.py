from typing import Annotated

from fastapi import APIRouter, Body, Query

from jobingo.domain.objectives import Objectives, Term
from jobingo.domain.places import PlaceReading, read_place
from jobingo.services import objectives
from jobingo.services.objectives import ObjectivesView
from jobingo_api.deps import CurrentUser, DbConn

router = APIRouter(prefix="/objectives", tags=["objectives"])


@router.get("")
def get_objectives(user: CurrentUser, conn: DbConn) -> ObjectivesView:
    """Never saved is the defaults, which filter nothing."""
    return objectives.view(conn, user.id)


@router.get("/places")
def read_places(
    name: Annotated[list[Term], Query(max_length=30)],
    radius_km: Annotated[int, Query(ge=0, le=200)] = 30,
) -> list[PlaceReading]:
    """How each accepted place is understood, and what it covers, before saving."""
    return [read_place(place, radius_km) for place in name]


@router.put("")
def save_objectives(
    body: Annotated[Objectives, Body()], user: CurrentUser, conn: DbConn
) -> ObjectivesView:
    """The whole document; the offers come back through the saved filters."""
    return objectives.save_objectives(conn, user.id, body)
