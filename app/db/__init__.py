import secrets
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.db.models import Base, User
from app.i18n import translate
from app.middleware.requestvars import g
from app.utils.logger import logger
from app.utils.paths import get_data_dir, get_db_path
from app.utils.security import get_password_hash

# DESKTOP-MODIFIED: lazily initialised — engine/SessionFactory are set by
# _ensure_db_initialized() instead of at module-import time, so the import
# order relative to environment variable bootstrap does not matter.
engine = None
_SessionFactory = None


def _ensure_db_initialized():
    """Create the database engine and session factory on first use."""
    global engine, _SessionFactory
    if engine is not None:
        return

    data_dir = get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)

    db_file = get_db_path()
    engine = create_engine(f'sqlite:///{db_file.as_posix()}',
                           pool_pre_ping=True,
                           echo=False,
                           poolclass=NullPool,
                           connect_args={"timeout": 60, "check_same_thread": False},
                           )
    _SessionFactory = sessionmaker(bind=engine, autocommit=False)


class _LazySessionFactory:
    """Proxy so `from app.db import SessionFactory` works with lazy init."""

    def __call__(self, *args, **kwargs):
        _ensure_db_initialized()
        return _SessionFactory(*args, **kwargs)


SessionFactory = _LazySessionFactory()


# Dependency
def get_db():
    _ensure_db_initialized()
    db = _SessionFactory()
    g().db = db
    try:
        yield db
    finally:
        delattr(g(), 'db')
        db.close()


def init() -> None:
    _ensure_db_initialized()
    with _SessionFactory() as db:
        user = db.query(User).filter_by(username='admin').one_or_none()
        if not user:
            initial_password = secrets.token_urlsafe(12)
            user = User()
            user.username = 'admin'
            user.password = get_password_hash(initial_password)
            user.name = "Admin"
            user.is_admin = True
            db.add(user)
            db.commit()
            logger.warning(translate('log.db.initial_admin_created', {'initial_password': initial_password}))
