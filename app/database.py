"""Connection to the SQLite database."""

from sqlmodel import Session, SQLModel, create_engine

from . import models  # noqa: F401 (registers the tables in SQLModel.metadata before create_all)
from .config import data_dir, database_url

data_dir.mkdir(exist_ok=True)

engine = create_engine(database_url, echo=False, connect_args={"check_same_thread": False})


def create_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
