"""Tables de la base et énumérations métier."""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel


class MissionStatus(str, Enum):
    DRAFT = "DRAFT"
    PLANNED = "PLANNED"
    LAUNCHED = "LAUNCHED"
    COMPLETED = "COMPLETED"
    ABORTED = "ABORTED"

    @property
    def label(self) -> str:
        return status_labels[self]

    @property
    def tone(self) -> str:
        return status_tones[self]

    @property
    def is_terminal(self) -> bool:
        return self in (MissionStatus.COMPLETED, MissionStatus.ABORTED)

    def can_transition_to(self, target: "MissionStatus") -> bool:
        return target in status_transitions[self]


status_labels = {
    MissionStatus.DRAFT: "Brouillon",
    MissionStatus.PLANNED: "Planifiée",
    MissionStatus.LAUNCHED: "En vol",
    MissionStatus.COMPLETED: "Terminée",
    MissionStatus.ABORTED: "Avortée",
}

status_tones = {
    MissionStatus.DRAFT: "neutral",
    MissionStatus.PLANNED: "info",
    MissionStatus.LAUNCHED: "accent",
    MissionStatus.COMPLETED: "success",
    MissionStatus.ABORTED: "danger",
}

status_progress = {
    MissionStatus.DRAFT: 5,
    MissionStatus.PLANNED: 30,
    MissionStatus.LAUNCHED: 70,
    MissionStatus.COMPLETED: 100,
    MissionStatus.ABORTED: 100,
}

# Transitions autorisées d'un statut vers un autre.
status_transitions = {
    MissionStatus.DRAFT: {MissionStatus.PLANNED, MissionStatus.ABORTED},
    MissionStatus.PLANNED: {MissionStatus.LAUNCHED, MissionStatus.ABORTED},
    MissionStatus.LAUNCHED: {MissionStatus.COMPLETED, MissionStatus.ABORTED},
    MissionStatus.COMPLETED: set(),
    MissionStatus.ABORTED: set(),
}


class Destination(str, Enum):
    LOW_EARTH_ORBIT = "LOW_EARTH_ORBIT"
    MOON = "MOON"
    MARS = "MARS"
    VENUS = "VENUS"
    JUPITER = "JUPITER"
    DEEP_SPACE = "DEEP_SPACE"

    @property
    def label(self) -> str:
        return destination_labels[self]

    @property
    def average_distance_km(self) -> float:
        return destination_distances[self]


destination_labels = {
    Destination.LOW_EARTH_ORBIT: "Orbite basse",
    Destination.MOON: "Lune",
    Destination.MARS: "Mars",
    Destination.VENUS: "Vénus",
    Destination.JUPITER: "Jupiter",
    Destination.DEEP_SPACE: "Espace lointain",
}

destination_distances = {
    Destination.LOW_EARTH_ORBIT: 0.4,
    Destination.MOON: 384_400,
    Destination.MARS: 225_000_000,
    Destination.VENUS: 41_000_000,
    Destination.JUPITER: 628_000_000,
    Destination.DEEP_SPACE: 1_400_000_000,
}


class LogLevel(str, Enum):
    INFO = "INFO"
    WARN = "WARN"
    CRITICAL = "CRITICAL"

    @property
    def tone(self) -> str:
        return log_tones[self]


log_tones = {
    LogLevel.INFO: "info",
    LogLevel.WARN: "warn",
    LogLevel.CRITICAL: "danger",
}


class Role(str, Enum):
    VIEWER = "VIEWER"
    OPERATOR = "OPERATOR"
    ADMIN = "ADMIN"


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

    mission: Optional[Mission] = Relationship(back_populates="logs")


class Account(SQLModel, table=True):
    __tablename__ = "account"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(max_length=60, unique=True, index=True)
    password_hash: str = Field(max_length=100)
    display_name: str = Field(max_length=80)
    enabled: bool = Field(default=True)

    roles: list["AccountRole"] = Relationship(
        back_populates="account",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class AccountRole(SQLModel, table=True):
    __tablename__ = "account_role"

    account_id: Optional[int] = Field(default=None, foreign_key="account.id", primary_key=True)
    role: Role = Field(primary_key=True)

    account: Optional[Account] = Relationship(back_populates="roles")