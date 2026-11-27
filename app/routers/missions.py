"""Pages des missions : liste, fiche, création, édition, statut, journal et suppression."""

from math import ceil

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlmodel import Session, func, select

from ..config import page_size
from ..database import get_session
from ..i18n import label, translator
from ..models import Agency, Destination, LaunchLog, LogLevel, Mission, MissionStatus
from ..security import require_role
from ..services.mission_search import (
    current_state,
    filtered_query,
    filters_are_active,
    page_window,
    sanitize_sort,
    session_key,
    sortable_columns,
    toggle_sort,
)
from ..services.missions import (
    add_log,
    code_taken,
    empty_form,
    form_fields,
    form_from_mission,
    load_mission,
    parse_id,
    read_form,
    touch,
    transition,
    validate_form,
)
from ..templating import flash, templates

router = APIRouter(tags=["pages"])


def render_form(request: Request, session: Session, form: dict, errors: dict):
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
    )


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
