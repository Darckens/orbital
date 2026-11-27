"""API JSON des missions : liste, fiche, création, modification, statut, journal et suppression."""

from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, func, select

from ...database import get_session
from ...models import Agency, Destination, LaunchLog, LogLevel, Mission, MissionStatus, max_id
from ...schemas import LaunchLogCreate, LaunchLogRead, MissionCreate, MissionDetail, MissionRead, MissionUpdate, StatusChange
from ...security import require_admin, require_operator

router = APIRouter(prefix="/api/missions", tags=["missions"])


def load_mission(mission_id: int, session: Session) -> Mission:
    mission = session.get(Mission, mission_id) if mission_id <= max_id else None
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission introuvable")
    return mission


@router.get("", response_model=list[MissionRead])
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


@router.get("/upcoming", response_model=list[MissionRead])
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


@router.get("/{mission_id}", response_model=MissionDetail)
def get_mission(mission_id: int, session: Session = Depends(get_session)):
    return load_mission(mission_id, session)


@router.post("", response_model=MissionRead, status_code=201)
def create_mission(data: MissionCreate, session: Session = Depends(get_session),
                   user: dict = Depends(require_operator)):
    if session.get(Agency, data.agency_id) is None:
        raise HTTPException(status_code=422, detail="Agence inexistante")
    if session.exec(select(Mission).where(func.upper(Mission.code) == data.code)).first():
        raise HTTPException(status_code=409, detail="Ce code de mission existe déjà")

    mission = Mission(**data.model_dump(), created_by=user["username"], updated_by=user["username"])
    session.add(mission)
    session.flush()
    session.add(LaunchLog(mission_id=mission.id, level=LogLevel.INFO, author=user["username"],
                          message=f"Mission créée au statut {mission.status.label}."))
    session.commit()
    session.refresh(mission)
    return mission


@router.put("/{mission_id}", response_model=MissionRead)
def update_mission(mission_id: int, data: MissionUpdate, session: Session = Depends(get_session),
                   user: dict = Depends(require_operator)):
    mission = load_mission(mission_id, session)
    for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(mission, field, value)
    mission.updated_at = datetime.utcnow()
    mission.updated_by = user["username"]
    mission.version += 1
    session.add(mission)
    session.commit()
    session.refresh(mission)
    return mission


@router.post("/{mission_id}/status", response_model=MissionRead)
def change_status(mission_id: int, data: StatusChange, session: Session = Depends(get_session),
                  user: dict = Depends(require_operator)):
    mission = load_mission(mission_id, session)
    if not mission.status.can_transition_to(data.target):
        raise HTTPException(
            status_code=409,
            detail=f"Transition {mission.status.value} vers {data.target.value} interdite",
        )
    level = LogLevel.CRITICAL if data.target == MissionStatus.ABORTED else LogLevel.INFO
    session.add(LaunchLog(mission_id=mission.id, level=level, author=user["username"],
                          message=f"Statut : {mission.status.label} -> {data.target.label}"))
    mission.status = data.target
    mission.updated_at = datetime.utcnow()
    mission.updated_by = user["username"]
    mission.version += 1
    session.add(mission)
    session.commit()
    session.refresh(mission)
    return mission


@router.delete("/{mission_id}", status_code=204)
def delete_mission(mission_id: int, session: Session = Depends(get_session),
                   user: dict = Depends(require_admin)):
    mission = load_mission(mission_id, session)
    session.delete(mission)
    session.commit()


@router.get("/{mission_id}/logs", response_model=list[LaunchLogRead])
def mission_logs(mission_id: int, session: Session = Depends(get_session)):
    mission = load_mission(mission_id, session)
    return sorted(mission.logs, key=lambda entry: entry.recorded_at, reverse=True)


@router.post("/{mission_id}/logs", response_model=LaunchLogRead, status_code=201)
def add_log(mission_id: int, data: LaunchLogCreate, session: Session = Depends(get_session),
            user: dict = Depends(require_operator)):
    mission = load_mission(mission_id, session)
    entry = LaunchLog(mission_id=mission.id, level=data.level, message=data.message, author=user["username"])
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry
