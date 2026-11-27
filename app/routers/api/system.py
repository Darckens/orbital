"""API JSON : état du service, statistiques de la flotte et comptes."""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ...database import get_session
from ...models import Account, Mission, MissionStatus
from ...schemas import AccountRead, FleetStats
from ...security import require_admin

router = APIRouter(tags=["système"])


@router.get("/api/status")
def service_status():
    return {"service": "orbital", "status": "GO"}


@router.get("/health")
def health():
    return {"status": "up"}


@router.get("/api/stats", response_model=FleetStats)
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


@router.get("/api/accounts", response_model=list[AccountRead])
def list_accounts(session: Session = Depends(get_session), user: dict = Depends(require_admin)):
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
