"""Page d'accueil, état du service et statistiques de flotte."""

from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from ..database import get_session
from ..models import Account, Agency, LaunchLog, Mission, MissionStatus
from ..schemas import AccountRead, FleetStats

router = APIRouter(tags=["système"])

call_sign = "ORBITAL-1"
motto = "Chaque tir commence par une checklist."

month_names = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]

templates = Jinja2Templates(directory="templates")


def long_date(value: date | None) -> str:
    if value is None:
        return "-"
    return f"{value.day} {month_names[value.month - 1]} {value.year}"


def short_date(value: date | None) -> str:
    if value is None:
        return "-"
    return value.strftime("%d/%m/%Y")


def stamp(value: datetime | None) -> str:
    if value is None:
        return "-"
    return value.strftime("%d/%m %H:%M:%S")


def countdown(days: int) -> str:
    if days == 0:
        return "T 0"
    return f"T-{days}" if days > 0 else f"T+{abs(days)}"


def money(value: Decimal | None, decimals: int = 2) -> str:
    """Montant en millions, à la française : espace fine puis virgule décimale."""
    if value is None:
        return "-"
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


templates.env.filters["long_date"] = long_date
templates.env.filters["short_date"] = short_date
templates.env.filters["stamp"] = stamp
templates.env.filters["countdown"] = countdown
templates.env.filters["money"] = money


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, session: Session = Depends(get_session)):
    missions = session.exec(select(Mission)).all()
    today = date.today()

    counts = {status: 0 for status in MissionStatus}
    total_budget = Decimal("0")
    for mission in missions:
        counts[mission.status] += 1
        if mission.budget_millions:
            total_budget += mission.budget_millions

    total = len(missions)
    finished = counts[MissionStatus.COMPLETED] + counts[MissionStatus.ABORTED]

    breakdown = [
        {
            "status": status,
            "count": counts[status],
            "share": round(counts[status] * 100 / total) if total else 0,
        }
        for status in MissionStatus
    ]

    planned = sorted(
        (mission for mission in missions if mission.status == MissionStatus.PLANNED),
        key=lambda mission: mission.launch_date,
    )
    upcoming = planned[:5]
    horizon = today + timedelta(days=30)
    imminent = [mission for mission in planned if today <= mission.launch_date <= horizon]

    telemetry = session.exec(
        select(LaunchLog).order_by(LaunchLog.recorded_at.desc()).limit(8)
    ).all()

    agency_stats = [
        {
            "code": agency.code,
            "name": agency.name,
            "country": agency.country,
            "mission_count": len(agency.missions),
            "total_budget": sum(
                (mission.budget_millions or Decimal("0") for mission in agency.missions),
                Decimal("0"),
            ),
        }
        for agency in session.exec(select(Agency).order_by(Agency.code)).all()
    ]

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "call_sign": call_sign,
            "motto": motto,
            "today": today,
            "total_missions": total,
            "active_missions": counts[MissionStatus.PLANNED] + counts[MissionStatus.LAUNCHED],
            "in_flight": counts[MissionStatus.LAUNCHED],
            "success_rate": round(counts[MissionStatus.COMPLETED] * 100 / finished) if finished else 0,
            "total_budget": total_budget,
            "breakdown": breakdown,
            "next_launch": upcoming[0] if upcoming else None,
            "upcoming": upcoming,
            "imminent": len(imminent),
            "telemetry": telemetry,
            "agency_stats": agency_stats,
        },
    )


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
def list_accounts(session: Session = Depends(get_session)):
    accounts = session.exec(select(Account).order_by(Account.username)).all()
    return [
        AccountRead(
            id=account.id,
            username=account.username,
            display_name=account.display_name,
            enabled=account.enabled,
            roles=[link.role for link in account.roles],
        )
        for account in accounts
    ]
