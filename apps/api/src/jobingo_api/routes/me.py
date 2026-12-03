from typing import Annotated

from fastapi import APIRouter, Depends

from jobingo.config import Settings
from jobingo.domain.users import User
from jobingo_api.deps import CurrentUser, get_settings

router = APIRouter(tags=["account"])


class Me(User):
    # What this server offers, so that the client hides what it refuses.
    mail_enabled: bool
    # Whether this account sees « Suivi de l'IA » (OBSERVABILITY_USERS).
    observability: bool


@router.get("/me")
def get_me(user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]) -> Me:
    return Me(
        **user.model_dump(),
        mail_enabled=settings.mail_enabled,
        observability=settings.sees_observability(user.username),
    )
