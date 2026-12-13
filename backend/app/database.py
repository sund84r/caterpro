from collections.abc import Iterator
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import Request
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import BACKEND_ROOT, settings


class Base(DeclarativeBase):
    pass


def sqlite_path(url: str) -> Path | None:
    """File path for a sqlite URL.

    ``sqlite:///./data/caterpro.db`` is ``backend/data/caterpro.db``.
    ``sqlite:////data/caterpro.db`` is ``/data/caterpro.db``.
    """
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return None
    raw = url[len(prefix) :].split("?", 1)[0]
    if raw in ("", ":memory:"):
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = BACKEND_ROOT / path
    return path


def absolute_sqlite_url(url: str) -> str:
    path = sqlite_path(url)
    if path is None:
        return url
    return "sqlite:///" + path.resolve().as_posix()


def ensure_sqlite_parent(url: str) -> None:
    path = sqlite_path(url)
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)


def make_engine(url: str) -> Engine:
    resolved = absolute_sqlite_url(url)
    ensure_sqlite_parent(resolved)
    return create_engine(resolved, connect_args={"check_same_thread": False})


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def run_migrations(url: str) -> None:
    resolved = absolute_sqlite_url(url)
    ensure_sqlite_parent(resolved)
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", (BACKEND_ROOT / "alembic").as_posix())
    config.set_main_option("sqlalchemy.url", resolved)
    command.upgrade(config, "head")


@event.listens_for(Engine, "connect")
def _sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    module = type(dbapi_connection).__module__
    if not module.startswith("sqlite3"):
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


engine = make_engine(settings.database_url)
SessionLocal = make_session_factory(engine)


def get_db(request: Request) -> Iterator[Session]:
    factory = getattr(request.app.state, "session_factory", SessionLocal)
    db = factory()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
