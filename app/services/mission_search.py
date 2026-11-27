"""Liste des missions : critères de recherche gardés en session, tri et pagination."""

from typing import Optional

from fastapi import Request
from sqlmodel import func, select

from ..models import Destination, Mission, MissionStatus

session_key = "mission_search"
default_sort = "launch_date,asc"

sortable_columns = {
    "code": Mission.code,
    "name": Mission.name,
    "status": Mission.status,
    "launch_date": Mission.launch_date,
    "crew_size": Mission.crew_size,
    "budget_millions": Mission.budget_millions,
}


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
