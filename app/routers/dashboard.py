"""Tableau de bord : prochain tir, répartition par statut, télémétrie et agences."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlmodel import Session, select

from ..database import get_session
from ..models import LaunchLog, Mission, MissionStatus
from ..services.agencies import agency_statistics
from ..templating import templates

router = APIRouter(tags=["pages"])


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

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "active_nav": "dashboard",
            "page_title": "nav.dashboard",
            "total_missions": total,
            "active_missions": counts[MissionStatus.PLANNED] + counts[MissionStatus.LAUNCHED],
            "success_rate": round(counts[MissionStatus.COMPLETED] * 100 / finished) if finished else 0,
            "total_budget": total_budget,
            "breakdown": breakdown,
            "next_launch": upcoming[0] if upcoming else None,
            "upcoming": upcoming,
            "imminent": len(imminent),
            "telemetry": telemetry,
            "agency_stats": agency_statistics(session),
        },
    )
