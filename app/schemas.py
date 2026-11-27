"""Schémas de l'API JSON : données acceptées en entrée et renvoyées en sortie."""

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import Destination, LogLevel, MissionStatus, Role, max_id


class AgencyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    country: Optional[str] = None
    founded_year: Optional[int] = None


class AgencyCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9-]{2,12}$")
    name: str = Field(min_length=2, max_length=120)
    country: Optional[str] = Field(default=None, max_length=80)
    founded_year: Optional[int] = Field(default=None, ge=1900)

    @field_validator("code")
    @classmethod
    def upper_code(cls, code: str) -> str:
        return code.upper()

    @field_validator("founded_year")
    @classmethod
    def past_year(cls, year: Optional[int]) -> Optional[int]:
        if year is not None and year > date.today().year:
            raise ValueError("année dans le futur")
        return year


class LaunchLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level: LogLevel
    message: str
    recorded_at: datetime
    author: Optional[str] = None


class LaunchLogCreate(BaseModel):
    level: LogLevel = LogLevel.INFO
    message: str = Field(min_length=1, max_length=500)


class MissionCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9-]{3,20}$")
    name: str = Field(min_length=3, max_length=140)
    description: Optional[str] = Field(default=None, max_length=2000)
    agency_id: int = Field(ge=1, le=max_id)
    destination: Destination
    launch_date: date
    crew_size: int = Field(default=0, ge=0, le=12)
    budget_millions: Optional[Decimal] = Field(default=None, ge=0, lt=10_000_000_000)

    @field_validator("code")
    @classmethod
    def upper_code(cls, code: str) -> str:
        return code.upper()


class MissionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=140)
    description: Optional[str] = Field(default=None, max_length=2000)
    destination: Optional[Destination] = None
    launch_date: Optional[date] = None
    crew_size: Optional[int] = Field(default=None, ge=0, le=12)
    budget_millions: Optional[Decimal] = Field(default=None, ge=0, lt=10_000_000_000)


class MissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: Optional[str] = None
    destination: Destination
    status: MissionStatus
    launch_date: date
    crew_size: int
    is_crewed: bool
    budget_millions: Optional[Decimal] = None
    progress_percent: int
    days_to_launch: int
    agency: AgencyRead
    created_at: datetime
    updated_at: datetime


class MissionDetail(MissionRead):
    logs: list[LaunchLogRead] = []


class StatusChange(BaseModel):
    target: MissionStatus


class AccountRead(BaseModel):
    id: int
    username: str
    display_name: str
    enabled: bool
    roles: list[Role] = []


class FleetStats(BaseModel):
    total_missions: int
    by_status: dict[str, int]
    active_missions: int
    total_budget_millions: Decimal
    next_launch: Optional[date] = None
