"""API JSON : état du service, agences et missions, avec leurs schémas d'entrée et de sortie."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlmodel import Session, func, select

from .database import countries, get_session
from .models import Account, Agency, Destination, LaunchLog, LogLevel, Mission, MissionStatus, Role, max_id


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
    country: Optional[str] = None
    founded_year: Optional[int] = Field(default=None, ge=1900)

    @field_validator("code")
    @classmethod
    def upper_code(cls, code: str) -> str:
        return code.upper()

    @field_validator("country")
    @classmethod
    def known_country(cls, country: Optional[str]) -> Optional[str]:
        if country and country not in countries:
            raise ValueError("pays absent de data/liste_pays.csv")
        return country or None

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


system_router = APIRouter(tags=["système"])
agency_router = APIRouter(prefix="/api/agencies", tags=["agences"])
mission_router = APIRouter(prefix="/api/missions", tags=["missions"])


@system_router.get("/api/status")
def service_status():
    return {"service": "orbital", "status": "GO"}


@system_router.get("/health")
def health():
    return {"status": "up"}


@system_router.get("/api/stats", response_model=FleetStats)
def fleet_stats(session: Session = Depends(get_session)):
    missions = session.exec(select(Mission)).all()

    by_status = {status.value: 0 for status in MissionStatus}
    total_budget = Decimal("0")
    upcoming = []
    for mission in missions:
        by_status[mission.status.value] += 1
        if mission.budget_millions:
            total_budget += mission.budget_millions
        if mission.launch_date >= date.today() and not mission.status.is_terminal:
            upcoming.append(mission.launch_date)

    return FleetStats(
        total_missions=len(missions),
        by_status=by_status,
        active_missions=by_status[MissionStatus.LAUNCHED.value],
        total_budget_millions=total_budget,
        next_launch=min(upcoming) if upcoming else None,
    )


@system_router.get("/api/accounts", response_model=list[AccountRead])
def list_accounts(session: Session = Depends(get_session)):
    accounts = session.exec(select(Account).order_by(Account.username)).all()
    return [
        AccountRead(
            id=account.id,
            username=account.username,
            display_name=account.display_name,
            enabled=account.enabled,
            roles=[account.role],
        )
        for account in accounts
    ]


@agency_router.get("", response_model=list[AgencyRead])
def list_agencies(session: Session = Depends(get_session)):
    return session.exec(select(Agency).order_by(Agency.name)).all()


@agency_router.get("/{agency_id}", response_model=AgencyRead)
def get_agency(agency_id: int, session: Session = Depends(get_session)):
    agency = session.get(Agency, agency_id) if agency_id <= max_id else None
    if agency is None:
        raise HTTPException(status_code=404, detail="Agence introuvable")
    return agency


@agency_router.get("/{agency_id}/missions", response_model=list[MissionRead])
def agency_missions(agency_id: int, session: Session = Depends(get_session)):
    if agency_id > max_id or session.get(Agency, agency_id) is None:
        raise HTTPException(status_code=404, detail="Agence introuvable")
    return session.exec(select(Mission).where(Mission.agency_id == agency_id)).all()


@agency_router.post("", response_model=AgencyRead, status_code=201)
def create_agency(data: AgencyCreate, session: Session = Depends(get_session)):
    if session.exec(select(Agency).where(func.upper(Agency.code) == data.code)).first():
        raise HTTPException(status_code=409, detail="Ce code d'agence existe déjà")
    agency = Agency(**data.model_dump())
    session.add(agency)
    session.commit()
    session.refresh(agency)
    return agency


def load_mission(mission_id: int, session: Session) -> Mission:
    mission = session.get(Mission, mission_id) if mission_id <= max_id else None
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission introuvable")
    return mission


@mission_router.get("", response_model=list[MissionRead])
def list_missions(
    session: Session = Depends(get_session),
    status: Optional[MissionStatus] = None,
    destination: Optional[Destination] = None,
    agency_id: Optional[int] = Query(default=None, le=max_id),
    search: Optional[str] = None,
):
    query = select(Mission)
    if status is not None:
        query = query.where(Mission.status == status)
    if destination is not None:
        query = query.where(Mission.destination == destination)
    if agency_id is not None:
        query = query.where(Mission.agency_id == agency_id)
    if search:
        pattern = f"%{search}%"
        query = query.where(Mission.code.ilike(pattern) | Mission.name.ilike(pattern))
    return session.exec(query.order_by(Mission.launch_date)).all()


@mission_router.get("/upcoming", response_model=list[MissionRead])
def upcoming_missions(
    days: int = Query(default=90, ge=1, le=3650),
    session: Session = Depends(get_session),
):
    horizon = date.today() + timedelta(days=days)
    query = (
        select(Mission)
        .where(Mission.launch_date >= date.today(), Mission.launch_date <= horizon)
        .order_by(Mission.launch_date)
    )
    return session.exec(query).all()


@mission_router.get("/{mission_id}", response_model=MissionDetail)
def get_mission(mission_id: int, session: Session = Depends(get_session)):
    return load_mission(mission_id, session)


@mission_router.post("", response_model=MissionRead, status_code=201)
def create_mission(data: MissionCreate, session: Session = Depends(get_session)):
    if session.get(Agency, data.agency_id) is None:
        raise HTTPException(status_code=422, detail="Agence inexistante")
    if session.exec(select(Mission).where(func.upper(Mission.code) == data.code)).first():
        raise HTTPException(status_code=409, detail="Ce code de mission existe déjà")

    mission = Mission(**data.model_dump(), created_by="system", updated_by="system")
    session.add(mission)
    session.flush()
    session.add(LaunchLog(mission_id=mission.id, level=LogLevel.INFO, author="api",
                          message=f"Mission créée au statut {mission.status.label}."))
    session.commit()
    session.refresh(mission)
    return mission


@mission_router.put("/{mission_id}", response_model=MissionRead)
def update_mission(mission_id: int, data: MissionUpdate, session: Session = Depends(get_session)):
    mission = load_mission(mission_id, session)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(mission, field, value)
    mission.updated_at = datetime.utcnow()
    mission.updated_by = "system"
    mission.version += 1
    session.add(mission)
    session.commit()
    session.refresh(mission)
    return mission


@mission_router.post("/{mission_id}/status", response_model=MissionRead)
def change_status(mission_id: int, data: StatusChange, session: Session = Depends(get_session)):
    mission = load_mission(mission_id, session)
    if not mission.status.can_transition_to(data.target):
        raise HTTPException(
            status_code=409,
            detail=f"Transition {mission.status.value} vers {data.target.value} interdite",
        )
    level = LogLevel.CRITICAL if data.target == MissionStatus.ABORTED else LogLevel.INFO
    session.add(LaunchLog(mission_id=mission.id, level=level, author="api",
                          message=f"Statut : {mission.status.label} -> {data.target.label}"))
    mission.status = data.target
    mission.updated_at = datetime.utcnow()
    mission.updated_by = "system"
    mission.version += 1
    session.add(mission)
    session.commit()
    session.refresh(mission)
    return mission


@mission_router.delete("/{mission_id}", status_code=204)
def delete_mission(mission_id: int, session: Session = Depends(get_session)):
    mission = load_mission(mission_id, session)
    session.delete(mission)
    session.commit()


@mission_router.get("/{mission_id}/logs", response_model=list[LaunchLogRead])
def mission_logs(mission_id: int, session: Session = Depends(get_session)):
    mission = load_mission(mission_id, session)
    return sorted(mission.logs, key=lambda entry: entry.recorded_at, reverse=True)


@mission_router.post("/{mission_id}/logs", response_model=LaunchLogRead, status_code=201)
def add_log(mission_id: int, data: LaunchLogCreate, session: Session = Depends(get_session)):
    mission = load_mission(mission_id, session)
    entry = LaunchLog(mission_id=mission.id, level=data.level, message=data.message, author="api")
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


router = APIRouter()
router.include_router(system_router)
router.include_router(agency_router)
router.include_router(mission_router)