"""Filtres Jinja de mise en forme : dates, horodatages, compte à rebours et montants."""

from datetime import date, datetime, timezone
from decimal import Decimal

from jinja2 import pass_context

from .i18n import month_names


@pass_context
def long_date(context, value: date | None) -> str:
    if value is None:
        return "-"
    month = month_names[context["lang"]][value.month - 1]
    if context["lang"] == "en":
        return f"{month} {value.day}, {value.year}"
    return f"{value.day} {month} {value.year}"


def short_date(value: date | None) -> str:
    if value is None:
        return "-"
    return value.strftime("%d/%m/%Y")


def stamp(value: datetime | None) -> str:
    """Les horodatages sont stockés en UTC : on les affiche à l'heure locale."""
    if value is None:
        return "-"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().strftime("%d/%m %H:%M:%S")


def countdown(days: int) -> str:
    if days == 0:
        return "T 0"
    return f"T-{days}" if days > 0 else f"T+{abs(days)}"


@pass_context
def money(context, value: Decimal | None, decimals: int = 2) -> str:
    """Montant en millions : 5 500,00 en français, 5,500.00 en anglais."""
    if value is None:
        return "-"
    text = f"{value:,.{decimals}f}"
    if context["lang"] == "en":
        return text
    return text.replace(",", " ").replace(".", ",")  # espace fine insécable entre les milliers
