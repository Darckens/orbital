"""Gabarits Jinja2 : données communes à toutes les pages, filtres et messages flash."""

from datetime import date
from time import perf_counter

from fastapi import Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, func, select

from . import formatting
from .config import author, call_sign, version
from .database import engine
from .i18n import current_lang, label, translator
from .models import Mission, MissionStatus
from .security import current_user, has_role


def flash(request: Request, kind: str, message: str) -> None:
    request.session[f"flash_{kind}"] = message


def global_context(request: Request) -> dict:
    """Données présentes sur toutes les pages : barre latérale, langue, messages."""
    lang = current_lang(request)
    t = translator(request)
    session = request.scope.get("session") or {}
    user = current_user(request)

    with Session(engine) as db:
        counts = db.exec(select(Mission.status, func.count()).group_by(Mission.status)).all()
    by_status = {status: total for status, total in counts}

    started = getattr(request.state, "started", None)

    return {
        "lang": lang,
        "t": t,
        "label": lambda value: label(t, value),
        "user": user,
        "can_write": has_role(user, "OPERATOR", "ADMIN"),
        "is_admin": has_role(user, "ADMIN"),
        "call_sign": call_sign,
        "version": version,
        "author": author,
        "fleet_total": sum(by_status.values()),
        "fleet_in_flight": by_status.get(MissionStatus.LAUNCHED, 0),
        "today": date.today(),
        "toast": session.pop("flash_toast", None),
        "error": session.pop("flash_error", None),
        "render_ms": round((perf_counter() - started) * 1000) if started else None,
    }


templates = Jinja2Templates(directory="templates", context_processors=[global_context])

templates.env.filters["long_date"] = formatting.long_date
templates.env.filters["short_date"] = formatting.short_date
templates.env.filters["stamp"] = formatting.stamp
templates.env.filters["countdown"] = formatting.countdown
templates.env.filters["money"] = formatting.money
