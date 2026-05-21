import sqlalchemy as sa
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DB_FILE


db_url = f"sqlite:///{DB_FILE}"

engine = sa.create_engine(db_url, echo=False, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def init_db():
    import app.models  # noqa: F401

    Base.metadata.create_all(engine)
    _run_lightweight_migrations()


def _run_lightweight_migrations():
    inspector = sa.inspect(engine)
    if "user_profile" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("user_profile")}
    with engine.begin() as conn:
        if "full_position_limit" not in columns:
            conn.exec_driver_sql("ALTER TABLE user_profile ADD COLUMN full_position_limit FLOAT")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
