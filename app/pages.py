"""Tableau de bord, agences, connexion et pages d'erreur."""

import logging
import re
import unicodedata
from datetime import date, timedelta
from decimal import Decimal
from http import HTTPStatus

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlmodel import Session, func, select

from . import mission_pages
from .database import countries, get_session, verify_password
from .models import Account, Agency, LaunchLog, Mission, MissionStatus, max_id
from .web import country_name, current_lang, flash, messages, require_role, templates, translator

router = APIRouter(tags=["pages"])
logger = logging.getLogger("orbital")

plain_paths = ("/api", "/static", "/docs", "/redoc", "/openapi.json", "/health")
agency_code_pattern = re.compile(r"[A-Z0-9-]{2,12}")

def agency_statistics(session: Session) -> list[dict]:
    """Missions et budget par agence, du plus grand portefeuille au plus petit."""
    count = func.count(Mission.id)
    budget = func.coalesce(func.sum(Mission.budget_millions), 0)
    rows = session.exec(
        select(Agency.id, Agency.code, Agency.name, Agency.country, count, budget)
        .join(Mission, Mission.agency_id == Agency.id, isouter=True)
        .group_by(Agency.id, Agency.code, Agency.name, Agency.country)
        .order_by(count.desc(), Agency.name)
    ).all()
    return [
        {
            "id": agency_id,
            "code": code,
            "name": name,
            "country": country,
            "mission_count": missions,
            "total_budget": Decimal(str(total)),
        }
        for agency_id, code, name, country, missions, total in rows
    ]


def render_error(request: Request, kind: str, status_code: int,
                 reason: str | None = None, page_title: str | None = None):
    return templates.TemplateResponse(
        request=request,
        name="pages/erreur.html",
        context={"kind": kind, "reason": reason, "page_title": page_title},
        status_code=status_code,
    )


def to_login(request: Request):
    if request.method == "GET":
        request.session["next"] = request.url.path
    return RedirectResponse(url="/login", status_code=303)


async def http_error(request: Request, exc):
    """Page protégée sans connexion : renvoi vers la connexion. Adresse inconnue : page 404 du site."""
    if request.url.path.startswith(plain_paths):
        return await http_exception_handler(request, exc)
    if exc.status_code == 401:
        return to_login(request)
    if exc.status_code == 403:
        return render_error(request, "denied", 403, page_title="error.deniedTitle")
    if exc.status_code in (404, 405):
        # 405 : adresse d'une action (déconnexion, suppression...) ouverte directement dans le navigateur
        phrases = (HTTPStatus.NOT_FOUND.phrase, HTTPStatus.METHOD_NOT_ALLOWED.phrase)
        reason = None if exc.detail in phrases else exc.detail
        return render_error(request, "404", exc.status_code, reason=reason, page_title="error.notFoundTitle")
    return await http_exception_handler(request, exc)


async def server_error(request: Request, exc: Exception):
    """Le détail technique part dans la console du serveur, jamais sur la page."""
    logger.exception("Erreur non gérée sur %s", request.url.path)
    if request.url.path.startswith(plain_paths):
        return JSONResponse({"detail": "Internal Server Error"}, status_code=500)
    return render_error(request, "500", 500, page_title="error.serverTitle")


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


@router.get("/agences", response_class=HTMLResponse)
def agencies_page(request: Request, session: Session = Depends(get_session)):
    stats = agency_statistics(session)
    top = max((row["mission_count"] for row in stats), default=0)
    for row in stats:
        row["share"] = row["mission_count"] * 100 // top if top else 0

    return templates.TemplateResponse(
        request=request,
        name="pages/agences.html",
        context={"active_nav": "agencies", "page_title": "nav.agencies", "agency_stats": stats},
    )


def load_agency(agency_id: int, session: Session, t) -> Agency:
    agency = session.get(Agency, agency_id) if agency_id <= max_id else None
    if agency is None:
        raise HTTPException(status_code=404, detail=t("error.agencyNotFound", id=agency_id))
    return agency


def agency_form(agency: Agency | None = None) -> dict:
    if agency is None:
        return {"id": None, "code": "", "name": "", "country": "", "founded_year": ""}
    return {
        "id": agency.id,
        "code": agency.code,
        "name": agency.name,
        "country": agency.country or "",
        "founded_year": "" if agency.founded_year is None else str(agency.founded_year),
    }


def read_agency_form(
    code: str = Form(default=""),
    name: str = Form(default=""),
    country: str = Form(default=""),
    founded_year: str = Form(default=""),
) -> dict:
    return {"code": code, "name": name, "country": country, "founded_year": founded_year}


def validate_agency(form: dict, session: Session, t) -> tuple[dict, dict]:
    """Contrôle chaque champ et renvoie (valeurs nettoyées, erreurs par champ)."""
    errors: dict[str, list[str]] = {}

    def fail(field: str, message: str) -> None:
        errors.setdefault(field, []).append(message)

    code = form["code"].strip().upper()
    if not code:
        fail("code", t("error.codeRequired"))
    elif not agency_code_pattern.fullmatch(code):
        fail("code", t("error.agencyCodeFormat"))
    else:
        clash = session.exec(select(Agency).where(func.upper(Agency.code) == code)).first()
        if clash is not None and clash.id != form["id"]:
            fail("code", t("error.agencyCodeTaken", code=code))

    name = form["name"].strip()
    if not name:
        fail("name", t("error.nameRequired"))
    elif len(name) > 120:
        fail("name", t("error.agencyNameLength"))

    country = form["country"].strip()
    if country and country not in countries:
        fail("country", t("error.country"))

    year = None
    text = form["founded_year"].strip()
    if text:
        if text.isdecimal() and 1900 <= int(text) <= date.today().year:
            year = int(text)
        else:
            fail("founded_year", t("error.foundedYear", max=date.today().year))

    values = {"code": code, "name": name, "country": country or None, "founded_year": year}
    return values, errors


def mission_count(session: Session, agency_id: int) -> int:
    return session.exec(select(func.count(Mission.id)).where(Mission.agency_id == agency_id)).one()


def sort_key(text: str) -> str:
    """Ordre alphabétique sans tenir compte des accents : « États-Unis » se range avec les E."""
    return unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode().lower()


def render_agency_form(request: Request, session: Session, form: dict, errors: dict,
                       agency: Agency | None = None):
    lang = current_lang(request)
    return templates.TemplateResponse(
        request=request,
        name="pages/agence.html",
        context={
            "active_nav": "agencies",
            "page_title": "agency.new" if agency is None else "agency.editTitle",
            "form": form,
            "errors": errors,
            "agency": agency,
            "mission_count": mission_count(session, agency.id) if agency else 0,
            "all_countries": sorted(countries, key=lambda name: sort_key(country_name(lang, name))),
        },
    )


@router.get("/agences/nouvelle", response_class=HTMLResponse)
def new_agency_form(request: Request, session: Session = Depends(get_session)):
    require_role(request, "OPERATOR", "ADMIN")
    return render_agency_form(request, session, agency_form(), {})


@router.post("/agences/nouvelle")
def create_agency(
    request: Request,
    form: dict = Depends(read_agency_form),
    session: Session = Depends(get_session),
):
    require_role(request, "OPERATOR", "ADMIN")
    t = translator(request)
    form["id"] = None

    values, errors = validate_agency(form, session, t)
    if errors:
        return render_agency_form(request, session, form, errors)

    agency = Agency(**values)
    session.add(agency)
    session.commit()

    flash(request, "toast", t("flash.agencyCreated", code=agency.code))
    return RedirectResponse(url="/agences", status_code=303)


@router.get("/agences/{agency_id:int}/editer", response_class=HTMLResponse)
def edit_agency_form(agency_id: int, request: Request, session: Session = Depends(get_session)):
    require_role(request, "OPERATOR", "ADMIN")
    agency = load_agency(agency_id, session, translator(request))
    return render_agency_form(request, session, agency_form(agency), {}, agency)


@router.post("/agences/{agency_id:int}/editer")
def edit_agency(
    agency_id: int,
    request: Request,
    form: dict = Depends(read_agency_form),
    session: Session = Depends(get_session),
):
    require_role(request, "OPERATOR", "ADMIN")
    t = translator(request)
    agency = load_agency(agency_id, session, t)
    form["id"] = agency.id

    values, errors = validate_agency(form, session, t)
    if errors:
        return render_agency_form(request, session, form, errors, agency)

    for field, value in values.items():
        setattr(agency, field, value)
    session.commit()

    flash(request, "toast", t("flash.agencyUpdated", code=agency.code))
    return RedirectResponse(url="/agences", status_code=303)


@router.post("/agences/{agency_id:int}/supprimer")
def delete_agency(agency_id: int, request: Request, session: Session = Depends(get_session)):
    """Refusée tant que des missions sont rattachées à l'agence."""
    require_role(request, "ADMIN")
    t = translator(request)
    agency = load_agency(agency_id, session, t)

    missions = mission_count(session, agency.id)
    if missions:
        flash(request, "error", t("agency.hasMissions", n=missions))
        return RedirectResponse(url=f"/agences/{agency.id}/editer", status_code=303)

    session.delete(agency)
    session.commit()

    search = request.session.get(mission_pages.session_key)
    if isinstance(search, dict) and search.get("agency") == agency_id:
        search["agency"] = None
        request.session[mission_pages.session_key] = search

    flash(request, "toast", t("flash.agencyDeleted"))
    return RedirectResponse(url="/agences", status_code=303)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pages/login.html",
        context={
            "failed": "erreur" in request.query_params,
            "logged_out": "deconnecte" in request.query_params,
        },
    )


@router.post("/login")
def login(
    request: Request,
    username: str = Form(default=""),
    password: str = Form(default=""),
    session: Session = Depends(get_session),
):
    account = session.exec(select(Account).where(Account.username == username)).first()
    if account is None or not account.enabled or not verify_password(password, account.password_hash):
        return RedirectResponse(url="/login?erreur", status_code=303)

    request.session["user"] = {
        "username": account.username,
        "roles": [account.role.value],
    }
    return RedirectResponse(url=request.session.pop("next", None) or "/", status_code=303)


@router.post("/deconnexion")
def logout(request: Request):
    """Ferme la session mais garde la langue choisie."""
    lang = request.session.get("lang")
    request.session.clear()
    if lang:
        request.session["lang"] = lang
    return RedirectResponse(url="/?deconnecte", status_code=303)


@router.post("/langue")
def change_language(request: Request, lang: str = Form(default="fr"), back: str = Form(default="/")):
    """Bouton de langue : change la langue puis renvoie sur la page d'où l'on vient.

    L'adresse de retour vient du navigateur : seul un chemin interne au site est accepté.
    """
    if lang in messages:
        request.session["lang"] = lang
    if not back.startswith("/") or back.startswith(("//", "/\\")):
        back = "/"
    return RedirectResponse(url=back, status_code=303)


@router.get("/acces-refuse", response_class=HTMLResponse)
def access_denied(request: Request):
    return render_error(request, "denied", 403, page_title="error.deniedTitle")