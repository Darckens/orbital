"""Missions : chargement, formulaire, validation, changements de statut et journal de bord."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

from fastapi import Form, HTTPException
from sqlmodel import Session, func, select

from ..i18n import label
from ..models import Agency, Destination, LaunchLog, LogLevel, Mission, MissionStatus, max_id

code_pattern = re.compile(r"[A-Za-z0-9-]{3,20}")
budget_limit = Decimal("10000000000")

form_fields = [
    "code", "name", "description", "agency_id", "status",
    "destination", "launch_date", "crew_size", "budget_millions",
]


def parse_id(text: str) -> int | None:
    """Identifiant envoyé par un formulaire : un entier positif de taille raisonnable, sinon None.

    isdigit() accepte « ² » que int() refuse : isdecimal() ne garde que de vrais chiffres.
    """
    if not text.isdecimal() or len(text) > 18:
        return None
    return int(text)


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
