from typing import Annotated

from fastapi import APIRouter, Body, Depends, Response

from jobingo.config import Settings
from jobingo.domain.users import Preferences, User
from jobingo.services.accounts import load_preferences, save_preferences
from jobingo_api.deps import CurrentUser, DbConn, get_settings

router = APIRouter(tags=["account"])


class Me(User, Preferences):
    # What this server offers, so that the client hides what it refuses.
    mail_enabled: bool
    # Whether this account sees « Suivi de l'IA » (OBSERVABILITY_USERS).
    observability: bool


@router.get("/me")
def get_me(
    user: CurrentUser, conn: DbConn, settings: Annotated[Settings, Depends(get_settings)]
) -> Me:
    return Me(
        **user.model_dump(),
        **load_preferences(conn, user.id).model_dump(),
        mail_enabled=settings.mail_enabled,
        observability=settings.sees_observability(user.username),
    )


@router.put("/me/preferences", status_code=204)
def save_my_preferences(
    body: Annotated[Preferences, Body()], user: CurrentUser, conn: DbConn
) -> Response:
    save_preferences(conn, user.id, body)
    return Response(status_code=204)
