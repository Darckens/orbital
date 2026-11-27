"""Tables de la base : agences, missions, journal de bord et comptes."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from .enums import Destination, LogLevel, MissionStatus, Role, status_progress

# Plus grand entier que SQLite sait stocker : au-delà, aucun identifiant ne peut exister.
max_id = 2**63 - 1


class Agency(SQLModel, table=True):
    __tablename__ = "agency"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(max_length=12, unique=True, index=True)
    name: str = Field(max_length=120)
    country: Optional[str] = Field(default=None, max_length=80)
    founded_year: Optional[int] = Field(default=None)

    missions: list["Mission"] = Relationship(back_populates="agency")


class Mission(SQLModel, table=True):
    __tablename__ = "mission"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(max_length=20, unique=True, index=True)
    name: str = Field(max_length=140)
    description: Optional[str] = Field(default=None, max_length=2000)
    agency_id: int = Field(foreign_key="agency.id")
    status: MissionStatus = Field(default=MissionStatus.DRAFT)
    destination: Destination
    launch_date: date
    crew_size: int = Field(default=0)
    budget_millions: Optional[Decimal] = Field(default=None, max_digits=12, decimal_places=2)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: Optional[str] = Field(default=None, max_length=80)
    updated_by: Optional[str] = Field(default=None, max_length=80)
    version: int = Field(default=0)

    agency: Optional[Agency] = Relationship(back_populates="missions")
    logs: list["LaunchLog"] = Relationship(
        back_populates="mission",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )

    @property
    def is_crewed(self) -> bool:
        return self.crew_size > 0

    @property
    def days_to_launch(self) -> int:
        return (self.launch_date - date.today()).days

    @property
    def progress_percent(self) -> int:
        return status_progress[self.status]


class LaunchLog(SQLModel, table=True):
    __tablename__ = "launch_log"

    id: Optional[int] = Field(default=None, primary_key=True)
    mission_id: int = Field(foreign_key="mission.id")
    level: LogLevel = Field(default=LogLevel.INFO)
    message: str = Field(max_length=500)
    recorded_at: datetime = Field(default_factory=datetime.utcnow)
    author: Optional[str] = Field(default=None, max_length=80)

    mission: Optional[Mission] = Relationship(back_populates="logs")


class Account(SQLModel, table=True):
    __tablename__ = "account"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(max_length=60, unique=True, index=True)
    password_hash: str = Field(max_length=100)
    display_name: str = Field(max_length=80)
    enabled: bool = Field(default=True)
    role: Role = Field(default=Role.VIEWER)
