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
    table_names = set(inspector.get_table_names())
    with engine.begin() as conn:
        if "user_profile" in table_names:
            columns = {column["name"] for column in inspector.get_columns("user_profile")}
            if "full_position_limit" not in columns:
                conn.exec_driver_sql("ALTER TABLE user_profile ADD COLUMN full_position_limit FLOAT")

        if "asset_snapshots" in table_names:
            columns = {column["name"] for column in inspector.get_columns("asset_snapshots")}
            if "snapshot_group_id" not in columns:
                conn.exec_driver_sql("ALTER TABLE asset_snapshots ADD COLUMN snapshot_group_id VARCHAR DEFAULT ''")

        if "ai_advices" in table_names:
            columns = {column["name"] for column in inspector.get_columns("ai_advices")}
            if "related_snapshot_id" not in columns:
                conn.exec_driver_sql("ALTER TABLE ai_advices ADD COLUMN related_snapshot_id INTEGER")
            if "snapshot_group_id" not in columns:
                conn.exec_driver_sql("ALTER TABLE ai_advices ADD COLUMN snapshot_group_id VARCHAR DEFAULT ''")
            if "suggested_action" not in columns:
                conn.exec_driver_sql("ALTER TABLE ai_advices ADD COLUMN suggested_action VARCHAR DEFAULT ''")
            if "risk_level" not in columns:
                conn.exec_driver_sql("ALTER TABLE ai_advices ADD COLUMN risk_level VARCHAR DEFAULT ''")
            if "prompt_version" not in columns:
                conn.exec_driver_sql("ALTER TABLE ai_advices ADD COLUMN prompt_version VARCHAR DEFAULT ''")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
