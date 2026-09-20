"""Connexion à la base SQLite et fourniture de sessions."""

from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

data_dir = Path(__file__).resolve().parent.parent / "data"
data_dir.mkdir(exist_ok=True)

database_url = f"sqlite:///{data_dir / 'orbital.db'}"
engine = create_engine(database_url, echo=False, connect_args={"check_same_thread": False})


def create_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session