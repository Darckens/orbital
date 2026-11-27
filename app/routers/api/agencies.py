"""API JSON des agences."""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, func, select

from ...database import get_session
from ...models import Agency, Mission, max_id
from ...schemas import AgencyCreate, AgencyRead, MissionRead
from ...security import require_operator

router = APIRouter(prefix="/api/agencies", tags=["agences"])


@router.get("", response_model=list[AgencyRead])
def list_agencies(session: Session = Depends(get_session)):
    return session.exec(select(Agency).order_by(Agency.name)).all()


@router.get("/{agency_id}", response_model=AgencyRead)
def get_agency(agency_id: int, session: Session = Depends(get_session)):
    agency = session.get(Agency, agency_id) if agency_id <= max_id else None
    if agency is None:
        raise HTTPException(status_code=404, detail="Agence introuvable")
    return agency


@router.get("/{agency_id}/missions", response_model=list[MissionRead])
def agency_missions(agency_id: int, session: Session = Depends(get_session)):
    if agency_id > max_id or session.get(Agency, agency_id) is None:
        raise HTTPException(status_code=404, detail="Agence introuvable")
    return session.exec(select(Mission).where(Mission.agency_id == agency_id)).all()


@router.post("", response_model=AgencyRead, status_code=201)
def create_agency(data: AgencyCreate, session: Session = Depends(get_session),
                  user: dict = Depends(require_operator)):
    if session.exec(select(Agency).where(func.upper(Agency.code) == data.code)).first():
        raise HTTPException(status_code=409, detail="Ce code d'agence existe déjà")
    agency = Agency(**data.model_dump())
    session.add(agency)
    session.commit()
    session.refresh(agency)
    return agency
