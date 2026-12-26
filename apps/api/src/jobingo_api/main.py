import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.routing import APIRoute
from starlette.middleware.trustedhost import TrustedHostMiddleware

from jobingo.config import Settings
from jobingo.db import Pool, connect, create_pool, migrate
from jobingo.llm.factory import create_llm_client
from jobingo.services import accounts, app_log
from jobingo_api.deps import get_current_user, require_mail, require_observability
from jobingo_api.routes import (
    actions,
    applications,
    cv,
    cv_drafts,
    cv_page,
    health,
    identity,
    letter_blocks,
    letters,
    mail,
    me,
    objectives,
    observability,
    offers,
    session,
)
from jobingo_api.security import (
    BodyLimitMiddleware,
    SameOriginWritesMiddleware,
    SecurityHeadersMiddleware,
)
from jobingo_api.spa import SpaFiles

log = logging.getLogger(__name__)
PURGE_EVERY_S = 3600.0


def _purge(pool: Pool) -> None:
    with pool.connection() as conn:
        accounts.purge_expired(conn)
        app_log.purge_expired(conn)


async def _purge_regularly(pool: Pool) -> None:
    """At startup, then while the server runs, which can be for months."""
    while True:
        try:
            await asyncio.to_thread(_purge, pool)
        except Exception:
            log.exception("the purge failed, and will be tried again")
        await asyncio.sleep(PURGE_EVERY_S)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings: Settings = app.state.settings
    # Before the migrations, which cannot be undone: a refused setting stops here.
    app.state.llm_client = create_llm_client(settings)
    with connect(settings.database_url) as conn:
        migrate(conn)
    pool = create_pool(settings.database_url)
    pool.open(wait=True)
    events_pool = create_pool(settings.database_url, max_size=1)
    events_pool.open(wait=True)
    app.state.pool = pool
    events = app_log.install(events_pool)
    purge = asyncio.create_task(_purge_regularly(pool))
    try:
        yield
    finally:
        purge.cancel()
        with suppress(asyncio.CancelledError):
            await purge
        app_log.uninstall(events)
        events_pool.close()
        pool.close()


def _operation_id(route: APIRoute) -> str:
    return route.name


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title="Jobingo",
        lifespan=lifespan,
        openapi_url="/api/openapi.json",
        docs_url=None,  # both pages load scripts from a CDN, which the CSP refuses
        redoc_url=None,
        generate_unique_id_function=_operation_id,
    )
    app.state.settings = settings

    # The last one added is the outermost: every response gets the headers.
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(SameOriginWritesMiddleware, allowed_origins=settings.allowed_origins)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)
    app.add_middleware(SecurityHeadersMiddleware)

    app.include_router(health.router, prefix="/api")
    app.include_router(session.router, prefix="/api")
    # Everything else needs a session, even a route that reads no account's data.
    logged_in = [Depends(get_current_user)]
    app.include_router(me.router, prefix="/api", dependencies=logged_in)
    # Before `cv`: its `/cv/{lang}` would take `/cv/drafts` for a language.
    app.include_router(cv_drafts.router, prefix="/api", dependencies=logged_in)
    app.include_router(cv.router, prefix="/api", dependencies=logged_in)
    app.include_router(cv_page.router, prefix="/api", dependencies=logged_in)
    app.include_router(identity.router, prefix="/api", dependencies=logged_in)
    app.include_router(
        observability.router,
        prefix="/api",
        dependencies=[*logged_in, Depends(require_observability)],
    )
    app.include_router(offers.router, prefix="/api", dependencies=logged_in)
    app.include_router(objectives.router, prefix="/api", dependencies=logged_in)
    app.include_router(applications.router, prefix="/api", dependencies=logged_in)
    app.include_router(letters.router, prefix="/api", dependencies=logged_in)
    app.include_router(letter_blocks.router, prefix="/api", dependencies=logged_in)
    with_mail = [*logged_in, Depends(require_mail)]
    app.include_router(mail.router, prefix="/api", dependencies=with_mail)
    app.include_router(actions.router, prefix="/api", dependencies=with_mail)

    # Absent in development, where the Vite dev server serves the client.
    if (settings.web_build_dir / "index.html").is_file():
        app.mount("/", SpaFiles(directory=settings.web_build_dir), name="client")
    return app
