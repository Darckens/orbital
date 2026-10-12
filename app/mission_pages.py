"""Pages des missions : liste, fiche, création, édition, statut, journal et suppression."""

import os
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from math import ceil
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlmodel import Session, func, select

from .database import get_session
from .models import Agency, Destination, LaunchLog, LogLevel, Mission, MissionStatus, max_id
from .web import flash, label, parse_id, require_role, templates, translator

router = APIRouter(tags=["pages"])

page_size = int(os.environ.get("ORBITAL_PAGE_SIZE", "8"))
session_key = "mission_search"
default_sort = "launch_date,asc"
code_pattern = re.compile(r"[A-Za-z0-9-]{3,20}")
budget_limit = Decimal("10000000000")

sortable_columns = {
    "code": Mission.code,
    "name": Mission.name,
    "status": Mission.status,
    "launch_date": Mission.launch_date,
    "crew_size": Mission.crew_size,
    "budget_millions": Mission.budget_millions,
}

form_fields = [
    "code", "name", "description", "agency_id", "status",
    "destination", "launch_date", "crew_size", "budget_millions",
]


def initial_state() -> dict:
    return {
        "query": None,
        "status": None,
        "destination": None,
        "agency": None,
        "crewed": False,
        "page": 0,
        "sort": default_sort,
    }


def current_state(request: Request) -> dict:
    """Critères gardés en session. Une valeur inconnue revient à « tous » au lieu de faire planter la liste."""
    stored = request.session.get(session_key)
    state = initial_state()
    if isinstance(stored, dict):
        state.update({key: stored[key] for key in state if key in stored})
    if state["status"] not in [status.value for status in MissionStatus]:
        state["status"] = None
    if state["destination"] not in [place.value for place in Destination]:
        state["destination"] = None
    if not isinstance(state["agency"], int):
        state["agency"] = None
    if not isinstance(state["page"], int):
        state["page"] = 0
    if not isinstance(state["query"], str):
        state["query"] = None
    state["crewed"] = state["crewed"] is True
    state["sort"] = sanitize_sort(state["sort"]) if isinstance(state["sort"], str) else default_sort
    return state


def sanitize_sort(requested: Optional[str]) -> str:
    """Le nom de colonne vient du client : il ne part en ORDER BY que s'il est connu."""
    if not requested:
        return default_sort
    parts = requested.split(",")
    if parts[0] not in sortable_columns:
        return default_sort
    descending = len(parts) > 1 and parts[1].lower() == "desc"
    return parts[0] + (",desc" if descending else ",asc")


def toggle_sort(sort: str, column: str) -> str:
    """Inverse le sens si la colonne est déjà celle du tri courant."""
    ascending = f"{column},asc"
    return f"{column},desc" if sort == ascending else ascending


def page_window(number: int, total_pages: int) -> list:
    """Pages proposées : la première, la dernière et les voisines de la page courante.

    None marque un trou, affiché « … », pour que la barre tienne même avec beaucoup de pages.
    """
    shown = []
    for i in range(total_pages):
        if i in (0, total_pages - 1) or abs(i - number) <= 1:
            shown.append(i)
        elif shown[-1] is not None:
            shown.append(None)
    return shown


def filters_are_active(state: dict) -> bool:
    return bool(
        (state["query"] or "").strip()
        or state["status"]
        or state["destination"]
        or state["agency"]
        or state["crewed"]
    )


def filtered_query(state: dict):
    query = select(Mission)

    term = (state["query"] or "").strip()
    if term:
        pattern = f"%{term}%"
        query = query.where(
            Mission.name.ilike(pattern)
            | Mission.code.ilike(pattern)
            | func.coalesce(Mission.description, "").ilike(pattern)
        )
    if state["status"]:
        query = query.where(Mission.status == MissionStatus(state["status"]))
    if state["destination"]:
        query = query.where(Mission.destination == Destination(state["destination"]))
    if state["agency"]:
        query = query.where(Mission.agency_id == state["agency"])
    if state["crewed"]:
        query = query.where(Mission.crew_size > 0)

    return query


def load_mission(mission_id: int, session: Session, t) -> Mission:
    mission = session.get(Mission, mission_id) if mission_id <= max_id else None
    if mission is None:
        raise HTTPException(status_code=404, detail=t("error.missionNotFound", id=mission_id))
    return mission


def add_log(session: Session, mission: Mission, level: LogLevel, message: str, author: Optional[str]) -> None:
    session.add(LaunchLog(mission_id=mission.id, level=level, message=message, author=author))


def transition(session: Session, mission: Mission, target: MissionStatus, t, author: str) -> Optional[str]:
    """Applique le changement de statut, ou renvoie le message de refus traduit.

    La ligne écrite dans le journal reste en français : c'est une donnée de la base.
    """
    current = mission.status
    if not current.can_transition_to(target):
        return t("error.transition", current=label(t, current), target=label(t, target))
    mission.status = target
    level = LogLevel.CRITICAL if target == MissionStatus.ABORTED else LogLevel.INFO
    add_log(session, mission, level, f"Statut : {current.label} -> {target.label}", author)
    return None


def touch(mission: Mission, username: str) -> None:
    mission.updated_by = username
    mission.updated_at = datetime.utcnow()
    mission.version += 1


def empty_form() -> dict:
    form = {field: "" for field in form_fields}
    form.update({"id": None, "status": MissionStatus.DRAFT.value, "crew_size": "0"})
    return form


def form_from_mission(mission: Mission) -> dict:
    return {
        "id": mission.id,
        "code": mission.code,
        "name": mission.name,
        "description": mission.description or "",
        "agency_id": str(mission.agency_id),
        "status": mission.status.value,
        "destination": mission.destination.value,
        "launch_date": mission.launch_date.isoformat(),
        "crew_size": str(mission.crew_size),
        "budget_millions": "" if mission.budget_millions is None else str(mission.budget_millions),
    }


def validate_form(form: dict, session: Session, t) -> tuple[dict, dict]:
    """Contrôle chaque champ et renvoie (valeurs converties, erreurs par champ)."""
    errors: dict[str, list[str]] = {}
    values: dict = {}

    def fail(field: str, message: str) -> None:
        errors.setdefault(field, []).append(message)

    if not form["code"].strip():
        fail("code", t("error.codeRequired"))
    if not code_pattern.fullmatch(form["code"]):
        fail("code", t("error.codeFormat"))

    if not form["name"].strip():
        fail("name", t("error.nameRequired"))
    if len(form["name"]) > 140:
        fail("name", t("error.nameLength"))

    if len(form["description"]) > 2000:
        fail("description", t("error.descriptionLength"))

    agency_id = parse_id(form["agency_id"])
    agency = session.get(Agency, agency_id) if agency_id is not None else None
    if agency is None:
        fail("agency_id", t("error.agency"))
    values["agency_id"] = agency.id if agency else None

    try:
        values["status"] = MissionStatus(form["status"])
    except ValueError:
        fail("status", t("error.status"))

    try:
        values["destination"] = Destination(form["destination"])
    except ValueError:
        fail("destination", t("error.destination"))

    try:
        values["launch_date"] = date.fromisoformat(form["launch_date"])
    except ValueError:
        fail("launch_date", t("error.launchDate"))

    try:
        values["crew_size"] = int(form["crew_size"])
        if values["crew_size"] < 0:
            fail("crew_size", t("error.crewNegative"))
        if values["crew_size"] > 12:
            fail("crew_size", t("error.crewMax"))
    except ValueError:
        fail("crew_size", t("error.crewInteger"))

    values["budget_millions"] = None
    if form["budget_millions"].strip():
        try:
            values["budget_millions"] = Decimal(form["budget_millions"])
            if values["budget_millions"] < 0:
                fail("budget_millions", t("error.budgetPositive"))
            elif not values["budget_millions"].is_finite() or values["budget_millions"] >= budget_limit:
                fail("budget_millions", t("error.budgetMax"))
        except InvalidOperation:
            fail("budget_millions", t("error.budgetNumber"))

    status = values.get("status")
    launch_date = values.get("launch_date")
    if status and launch_date and "launch_date" not in errors:
        if status == MissionStatus.PLANNED and launch_date < date.today():
            fail("launch_date", t("error.plannedPast"))
        elif status == MissionStatus.COMPLETED and launch_date > date.today():
            fail("launch_date", t("error.completedFuture"))

    values["code"] = form["code"].strip().upper()
    values["name"] = form["name"].strip()
    values["description"] = form["description"] or None
    return values, errors


def code_taken(session: Session, code: str, mission_id: Optional[int]) -> bool:
    clash = session.exec(select(Mission).where(func.upper(Mission.code) == code)).first()
    return clash is not None and clash.id != mission_id


def render_form(request: Request, session: Session, form: dict, errors: dict, status_code: int = 200):
    return templates.TemplateResponse(
        request=request,
        name="pages/formulaire.html",
        context={
            "active_nav": "missions",
            "page_title": "action.new" if form["id"] is None else "form.editTitle",
            "form": form,
            "errors": errors,
            "all_statuses": list(MissionStatus),
            "all_destinations": list(Destination),
            "all_agencies": session.exec(select(Agency).order_by(Agency.name)).all(),
        },
        status_code=status_code,
    )


def read_form(
    code: str = Form(default=""),
    name: str = Form(default=""),
    description: str = Form(default=""),
    agency_id: str = Form(default=""),
    status: str = Form(default=""),
    destination: str = Form(default=""),
    launch_date: str = Form(default=""),
    crew_size: str = Form(default=""),
    budget_millions: str = Form(default=""),
) -> dict:
    return {
        "code": code,
        "name": name,
        "description": description,
        "agency_id": agency_id,
        "status": status,
        "destination": destination,
        "launch_date": launch_date,
        "crew_size": crew_size,
        "budget_millions": budget_millions,
    }


@router.get("/missions", response_class=HTMLResponse)
def mission_list(request: Request, session: Session = Depends(get_session)):
    state = current_state(request)
    query = filtered_query(state)

    total = session.exec(select(func.count()).select_from(query.subquery())).one()
    total_pages = ceil(total / page_size) if total else 0
    number = min(state["page"], total_pages - 1) if total_pages else 0

    name, direction = state["sort"].split(",")
    column = sortable_columns[name]
    ordered = query.order_by(column.desc() if direction == "desc" else column)

    missions = session.exec(ordered.offset(number * page_size).limit(page_size)).all()

    return templates.TemplateResponse(
        request=request,
        name="pages/missions.html",
        context={
            "active_nav": "missions",
            "page_title": "nav.missions",
            "missions": missions,
            "total": total,
            "number": number,
            "total_pages": total_pages,
            "page_numbers": page_window(number, total_pages),
            "state": state,
            "sort": state["sort"],
            "toggles": {name: toggle_sort(state["sort"], name) for name in sortable_columns},
            "filters_active": filters_are_active(state),
            "all_statuses": list(MissionStatus),
            "all_destinations": list(Destination),
            "all_agencies": session.exec(select(Agency).order_by(Agency.name)).all(),
        },
    )


@router.post("/missions/filtrer")
def apply_filters(
    request: Request,
    q: str = Form(default=""),
    status: str = Form(default=""),
    destination: str = Form(default=""),
    agency: str = Form(default=""),
    crewed: str = Form(default=""),
    sort: str = Form(default=""),
    page: str = Form(default=""),
):
    """Entrée unique des critères : recherche, tri et pagination.

    L'état est rangé en session puis le navigateur est redirigé, ce qui garde
    l'adresse propre et rend le rafraîchissement sans effet.
    """
    state = current_state(request)

    state["query"] = q.strip() or None
    state["status"] = status or None
    state["destination"] = destination or None
    state["agency"] = parse_id(agency)
    state["crewed"] = crewed == "true"
    state["sort"] = sanitize_sort(sort) if sort else state["sort"]
    state["page"] = parse_id(page) or 0

    request.session[session_key] = state
    return RedirectResponse(url="/missions", status_code=303)


@router.post("/missions/reinitialiser")
def reset_filters(request: Request):
    request.session.pop(session_key, None)
    return RedirectResponse(url="/missions", status_code=303)


@router.get("/missions/nouvelle", response_class=HTMLResponse)
def new_mission_form(request: Request, session: Session = Depends(get_session)):
    require_role(request, "OPERATOR", "ADMIN")
    return render_form(request, session, empty_form(), {})


@router.post("/missions/nouvelle")
def create_mission(
    request: Request,
    form: dict = Depends(read_form),
    session: Session = Depends(get_session),
):
    user = require_role(request, "OPERATOR", "ADMIN")
    t = translator(request)
    form["id"] = None

    values, errors = validate_form(form, session, t)
    if not errors and code_taken(session, values["code"], None):
        errors["code"] = [t("error.codeTaken", code=values["code"])]
    if errors:
        return render_form(request, session, form, errors)

    mission = Mission(
        code=values["code"],
        name=values["name"],
        description=values["description"],
        agency_id=values["agency_id"],
        status=values["status"],
        destination=values["destination"],
        launch_date=values["launch_date"],
        crew_size=max(0, values["crew_size"]),
        budget_millions=values["budget_millions"],
        created_by=user["username"],
        updated_by=user["username"],
    )
    session.add(mission)
    session.flush()
    add_log(session, mission, LogLevel.INFO, f"Mission créée au statut {mission.status.label}.", user["username"])
    session.commit()

    flash(request, "toast", t("flash.created", code=mission.code))
    return RedirectResponse(url=f"/missions/{mission.id}", status_code=303)


@router.get("/missions/{mission_id:int}", response_class=HTMLResponse)
def mission_detail(mission_id: int, request: Request, session: Session = Depends(get_session)):
    mission = load_mission(mission_id, session, translator(request))
    logs = session.exec(
        select(LaunchLog)
        .where(LaunchLog.mission_id == mission.id)
        .order_by(LaunchLog.recorded_at.desc())
    ).all()

    return templates.TemplateResponse(
        request=request,
        name="pages/mission.html",
        context={
            "active_nav": "missions",
            "page_title": mission.code,
            "mission": mission,
            "logs": logs,
            "next_statuses": [s for s in MissionStatus if mission.status.can_transition_to(s)],
            "all_levels": list(LogLevel),
        },
    )


@router.get("/missions/{mission_id:int}/editer", response_class=HTMLResponse)
def edit_mission_form(mission_id: int, request: Request, session: Session = Depends(get_session)):
    require_role(request, "OPERATOR", "ADMIN")
    mission = load_mission(mission_id, session, translator(request))
    return render_form(request, session, form_from_mission(mission), {})


@router.post("/missions/{mission_id:int}/editer")
def edit_mission(
    mission_id: int,
    request: Request,
    form: dict = Depends(read_form),
    session: Session = Depends(get_session),
):
    user = require_role(request, "OPERATOR", "ADMIN")
    t = translator(request)
    mission = load_mission(mission_id, session, t)
    form["id"] = mission.id

    values, errors = validate_form(form, session, t)
    if not errors and code_taken(session, values["code"], mission.id):
        errors["code"] = [t("error.codeTaken", code=values["code"])]
    if not errors and values["status"] != mission.status \
            and not mission.status.can_transition_to(values["status"]):
        errors["status"] = [t("error.transition", current=label(t, mission.status),
                              target=label(t, values["status"]))]
    if errors:
        return render_form(request, session, form, errors)

    # La révision n'augmente que si un champ a vraiment changé : on compare avant et après.
    before = [getattr(mission, field) for field in form_fields]

    mission.code = values["code"]
    mission.name = values["name"]
    mission.description = values["description"]
    mission.agency_id = values["agency_id"]
    mission.destination = values["destination"]
    mission.launch_date = values["launch_date"]
    mission.crew_size = max(0, values["crew_size"])
    mission.budget_millions = values["budget_millions"]
    if values["status"] != mission.status:
        transition(session, mission, values["status"], t, user["username"])

    if [getattr(mission, field) for field in form_fields] != before:
        touch(mission, user["username"])
    session.commit()

    flash(request, "toast", t("flash.updated", code=values["code"]))
    return RedirectResponse(url=f"/missions/{mission.id}", status_code=303)


@router.post("/missions/{mission_id:int}/statut")
def change_status(
    mission_id: int,
    request: Request,
    target: str = Form(default=""),
    session: Session = Depends(get_session),
):
    user = require_role(request, "OPERATOR", "ADMIN")
    t = translator(request)
    mission = load_mission(mission_id, session, t)

    try:
        wanted = MissionStatus(target)
    except ValueError:
        flash(request, "error", t("error.unknownStatus"))
        return RedirectResponse(url=f"/missions/{mission.id}", status_code=303)

    refused = transition(session, mission, wanted, t, user["username"])
    if refused:
        flash(request, "error", refused)
    else:
        touch(mission, user["username"])
        session.commit()
        flash(request, "toast", t("flash.status", code=mission.code, status=label(t, wanted)))
    return RedirectResponse(url=f"/missions/{mission.id}", status_code=303)


@router.post("/missions/{mission_id:int}/journal")
def add_log_entry(
    mission_id: int,
    request: Request,
    level: str = Form(default=""),
    message: str = Form(default=""),
    session: Session = Depends(get_session),
):
    """Entrée ajoutée à la main : elle ne compte pas comme une modification de la mission."""
    user = require_role(request, "OPERATOR", "ADMIN")
    t = translator(request)
    mission = load_mission(mission_id, session, t)

    try:
        wanted = LogLevel(level)
    except ValueError:
        flash(request, "error", t("error.logLevel"))
        return RedirectResponse(url=f"/missions/{mission.id}", status_code=303)

    text = message.strip()
    if not 1 <= len(text) <= 500:
        flash(request, "error", t("error.logMessage"))
    else:
        add_log(session, mission, wanted, text, user["username"])
        session.commit()
        flash(request, "toast", t("flash.logAdded"))
    return RedirectResponse(url=f"/missions/{mission.id}", status_code=303)


@router.post("/missions/{mission_id:int}/supprimer")
def delete_mission(mission_id: int, request: Request, session: Session = Depends(get_session)):
    require_role(request, "ADMIN")
    t = translator(request)
    mission = load_mission(mission_id, session, t)
    session.delete(mission)
    session.commit()

    flash(request, "toast", t("flash.deleted"))
    return RedirectResponse(url="/missions", status_code=303)