"""Agences : statistiques par agence, lecture et validation du formulaire."""

import re
from datetime import date
from decimal import Decimal

from fastapi import Form, HTTPException
from sqlmodel import Session, func, select

from ..models import Agency, Mission, max_id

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
    if len(country) > 80:
        fail("country", t("error.countryLength"))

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
