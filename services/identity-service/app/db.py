from collections.abc import Generator
from sqlalchemy.orm import Session
from kim_common.db import Base, create_service_engine, create_session_factory, get_db_session
from app.config import get_settings

settings = get_settings()
engine = create_service_engine(settings.database_url, settings.db_schema)
SessionLocal = create_session_factory(engine)


def get_db() -> Generator[Session, None, None]:
    yield from get_db_session(SessionLocal)


__all__ = ["Base", "SessionLocal", "engine", "get_db"]
