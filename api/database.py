from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.config import (
    get_database_url,
    get_db_max_overflow,
    get_db_pool_recycle_seconds,
    get_db_pool_size,
    get_db_pool_timeout_seconds,
)

DATABASE_URL = get_database_url()

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
_engine_kwargs = {
    "future": True,
    "pool_pre_ping": True,
    "connect_args": _connect_args,
}

if not DATABASE_URL.startswith("sqlite"):
    _engine_kwargs.update(
        {
            "pool_size": get_db_pool_size(),
            "max_overflow": get_db_max_overflow(),
            "pool_recycle": get_db_pool_recycle_seconds(),
            "pool_timeout": get_db_pool_timeout_seconds(),
        }
    )

engine = create_engine(DATABASE_URL, **_engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


@contextmanager
def get_db_session():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

