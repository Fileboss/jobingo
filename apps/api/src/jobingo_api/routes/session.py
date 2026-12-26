from typing import Annotated

from fastapi import APIRouter, Body, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from jobingo.config import Settings
from jobingo.domain.users import User
from jobingo.services import accounts
from jobingo_api.deps import SESSION_COOKIE, DbConn, get_settings
from jobingo_api.schemas import Refused

router = APIRouter(prefix="/session", tags=["account"])


class Credentials(BaseModel):
    # Bounded, so that hashing a huge password costs nothing to refuse.
    username: str = Field(max_length=100)
    password: str = Field(max_length=1024)


def _refused(code: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=code, content=Refused(message=message).model_dump())


@router.post(
    "",
    response_model=User,
    responses={
        401: {"model": Refused, "description": "Wrong username or password"},
        429: {"model": Refused, "description": "Too many failed attempts"},
    },
)
def log_in(
    credentials: Annotated[Credentials, Body()],
    request: Request,
    conn: DbConn,
    settings: Annotated[Settings, Depends(get_settings)],
    response: Response,
) -> User | JSONResponse:
    """Opens a session in an HttpOnly cookie. The same refusal whether the name exists or not."""
    try:
        # Behind the proxy, the address it forwards (see FORWARDED_ALLOW_IPS in the image).
        client = request.client.host if request.client else ""
        user = accounts.authenticate(conn, credentials.username, credentials.password, client)
    except accounts.TooManyAttemptsError:
        return _refused(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Trop d’essais manqués. Patientez un quart d’heure avant de réessayer.",
        )
    if user is None:
        return _refused(status.HTTP_401_UNAUTHORIZED, "Identifiant ou mot de passe incorrect.")
    previous = request.cookies.get(SESSION_COOKIE)
    if previous is not None:
        accounts.close_session(conn, previous)  # this browser's, which the new one replaces
    response.set_cookie(
        SESSION_COOKIE,
        accounts.open_session(conn, user.id),
        max_age=int(accounts.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
    )
    return user


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def log_out(
    request: Request,
    conn: DbConn,
    settings: Annotated[Settings, Depends(get_settings)],
    response: Response,
) -> None:
    """Closes the session, if any: logging out twice is not an error."""
    token = request.cookies.get(SESSION_COOKIE)
    if token is not None:
        accounts.close_session(conn, token)
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=settings.session_cookie_secure, samesite="lax"
    )
