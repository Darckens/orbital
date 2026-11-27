"""Pages des agences : liste, création, édition et suppression."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlmodel import Session

from ..database import get_session
from ..i18n import translator
from ..models import Agency
from ..security import require_role
from ..services.agencies import (
    agency_form,
    agency_statistics,
    load_agency,
    mission_count,
    read_agency_form,
    validate_agency,
)
from ..services.mission_search import session_key
from ..templating import flash, templates

router = APIRouter(tags=["pages"])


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


def render_agency_form(request: Request, session: Session, form: dict, errors: dict,
                       agency: Agency | None = None):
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

    search = request.session.get(session_key)
    if isinstance(search, dict) and search.get("agency") == agency_id:
        search["agency"] = None
        request.session[session_key] = search

    flash(request, "toast", t("flash.agencyDeleted"))
    return RedirectResponse(url="/agences", status_code=303)
