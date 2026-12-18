from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import ensure_data_dir, settings


class Base(DeclarativeBase):
    pass


def get_database_url() -> str:
    ensure_data_dir()
    db_file = settings.resolved_db_path()
    db_file.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_file}"


engine = create_engine(
    get_database_url(),
    connect_args={"check_same_thread": False, "timeout": 15.0},
    future=True,
)


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=15000;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def ensure_fts5_table(db: Session) -> None:
    """Create FTS5 virtual table and apply safe incremental column upgrades."""
    cols = db.execute(text("PRAGMA table_info(conversation_messages)")).fetchall()
    col_names = {r[1] for r in cols}
    if cols and "payload_json" not in col_names:
        db.execute(text("ALTER TABLE conversation_messages ADD COLUMN payload_json TEXT"))

    si_cols = db.execute(text("PRAGMA table_info(saved_items)")).fetchall()
    si_names = {r[1] for r in si_cols}
    if si_cols and "resource_type" not in si_names:
        db.execute(text("ALTER TABLE saved_items ADD COLUMN resource_type VARCHAR(32) NOT NULL DEFAULT 'url'"))
    if si_cols:
        db.execute(
            text(
                "UPDATE saved_items SET thumbnail_url = NULL "
                "WHERE platform = 'github' AND ("
                "thumbnail_url LIKE '%avatars.githubusercontent.com%' OR "
                "thumbnail_url LIKE '%gravatar.com%' OR "
                "thumbnail_url LIKE '%contrib.rocks%')"
            )
        )

    db.execute(
        text(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
                item_id UNINDEXED,
                title,
                url,
                user_note,
                extracted_text,
                ai_summary,
                ai_intention,
                tags_text,
                technologies_text,
                tokenize = 'unicode61'
            );
            """
        )
    )
    db.commit()
