"""FR/EN translations: language choice, translation function and enum labels.

The texts live in locales/fr.json and locales/en.json.
"""

import json
from enum import Enum
from pathlib import Path

from fastapi import Request

from .models import destination_labels, status_labels

locales_dir = Path(__file__).resolve().parent / "locales"

month_names = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin",
           "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    "en": ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December"],
}

messages = {
    lang: json.loads((locales_dir / f"{lang}.json").read_text(encoding="utf-8"))
    for lang in ("fr", "en")
}

# In French, status and destination labels come straight from the enums.
messages["fr"].update({f"MissionStatus.{status.value}": text for status, text in status_labels.items()})
messages["fr"].update({f"Destination.{place.value}": text for place, text in destination_labels.items()})


def current_lang(request: Request) -> str:
    """?lang=en on any address changes the language, which is then kept in the session."""
    session = request.scope.get("session")
    if session is None:
        return "fr"
    requested = request.query_params.get("lang")
    if requested in messages:
        session["lang"] = requested
    return session.get("lang", "fr")


def translator(request: Request):
    """Return the translation function for the current language."""
    lang = current_lang(request)

    def t(key: str, **values) -> str:
        text = messages[lang].get(key, key)
        return text.format(**values) if values else text

    return t


def label(t, value: Enum) -> str:
    """Translated label of a status, a destination or a role."""
    return t(f"{type(value).__name__}.{value.value}")
