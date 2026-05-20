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


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

