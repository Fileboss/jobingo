from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from jobingo.config import Settings
from jobingo.db import Conn, Pool
from jobingo.domain.users import User
from jobingo.llm.client import LLMClient
from jobingo.llm.factory import budget
from jobingo.llm.journal import Budget
from jobingo.services.accounts import session_user

SESSION_COOKIE = "jobingo_session"


def get_pool(request: Request) -> Pool:
    return request.app.state.pool


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(pool: Annotated[Pool, Depends(get_pool)]) -> Iterator[Conn]:
    with pool.connection() as conn:
        yield conn


DbConn = Annotated[Conn, Depends(get_db)]


def get_current_user(request: Request, conn: DbConn) -> User:
    """Who is calling, from the session cookie. Every route on an account's data uses it."""
    token = request.cookies.get(SESSION_COOKIE)
    user = None if token is None else session_user(conn, token)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_mail(settings: Annotated[Settings, Depends(get_settings)]) -> None:
    """On the mail and send routes: refused, before anything runs, when mail is off."""
    if not settings.mail_enabled:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "La messagerie est désactivée sur ce serveur."
        )


def require_observability(
    user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]
) -> None:
    """On the observability routes: refused to an account that OBSERVABILITY_USERS leaves out."""
    if not settings.sees_observability(user.username):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Le suivi de l'IA n'est pas ouvert à ce compte."
        )


def get_llm_client(request: Request) -> LLMClient | None:
    """None without an API key. Built once at startup; tests put a fake in its place."""
    return request.app.state.llm_client


LlmClient = Annotated[LLMClient | None, Depends(get_llm_client)]


def get_budget(settings: Annotated[Settings, Depends(get_settings)]) -> Budget:
    return budget(settings)


LlmBudget = Annotated[Budget, Depends(get_budget)]
