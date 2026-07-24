from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    from app.db.models import Base
    Base.metadata.create_all(bind=engine)
    _migrate_chat_messages()
    _migrate_users()


def _migrate_chat_messages():
    """Add new columns to chat_messages if they don't exist yet."""
    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA table_info(chat_messages)"))
        existing = {row[1] for row in result}
        if "conversation_id" not in existing:
            conn.execute(text("ALTER TABLE chat_messages ADD COLUMN conversation_id INTEGER"))
        if "model_name" not in existing:
            conn.execute(text("ALTER TABLE chat_messages ADD COLUMN model_name VARCHAR(100)"))
        conn.commit()


def _migrate_users():
    """Add role column to users if it doesn't exist."""
    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA table_info(users)"))
        existing = {row[1] for row in result}
        if "role" not in existing:
            conn.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'user'"))
        conn.commit()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
