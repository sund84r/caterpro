from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import seed_accounts
from app.catalog import seed_catalog
from app.clock import Clock
from app.config import settings
from app.database import absolute_sqlite_url, make_engine, make_session_factory, run_migrations
from app.errors import AuthError, BookingError, RateLimitError
from app.hosting import assert_configured_passwords, assert_stored_passwords, cors_allow_origins
from app.ratelimit import SlidingWindowLimiter
from app.routers import assistant as assistant_router
from app.routers import auth as auth_router
from app.routers import bookings as bookings_router
from app.routers import catalog as catalog_router
from app.routers import health as health_router
from app.security import SecurityHeadersMiddleware
from app.service import seed_meal_slots
from app.spa import register_spa


def prepare_database(session, clock: Clock) -> None:
    assert_configured_passwords(session)
    seed_accounts(session, clock)
    assert_stored_passwords(session)
    seed_catalog(session)
    seed_meal_slots(session)


def create_app(database_url: str | None = None, testing: bool = False) -> FastAPI:
    url = absolute_sqlite_url(database_url or settings.database_url)
    app_engine = make_engine(url)
    session_factory = make_session_factory(app_engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        run_migrations(app.state.database_url)
        db = app.state.session_factory()
        try:
            prepare_database(db, app.state.clock)
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        yield
        app.state.engine.dispose()

    app = FastAPI(title="CaterPro", lifespan=lifespan)
    app.state.testing = testing
    app.state.database_url = url
    app.state.engine = app_engine
    app.state.session_factory = session_factory
    app.state.clock = Clock(settings.shop_timezone)
    app.state.auth_limiter = SlidingWindowLimiter()
    app.state.assistant_limiter = SlidingWindowLimiter()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_allow_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Retry-After"],
    )
    app.add_middleware(SecurityHeadersMiddleware)

    @app.exception_handler(BookingError)
    def booking_error(_request, exc: BookingError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    def auth_error(_request, exc: AuthError) -> JSONResponse:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after is not None else None
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=headers)

    app.exception_handler(AuthError)(auth_error)
    app.exception_handler(RateLimitError)(auth_error)

    app.include_router(health_router.router, prefix="/api")
    app.include_router(auth_router.router, prefix="/api")
    app.include_router(catalog_router.router, prefix="/api")
    app.include_router(bookings_router.router, prefix="/api")
    app.include_router(assistant_router.router, prefix="/api")
    register_spa(app)
    return app


app = create_app()
