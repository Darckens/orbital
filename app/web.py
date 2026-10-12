"""Outils communs aux pages HTML : gabarits, mise en forme, langue et session."""

from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from time import perf_counter

from fastapi import HTTPException, Request
from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from sqlmodel import Session, func, select

from .database import countries, engine
from .models import Mission, MissionStatus, destination_labels, status_labels

call_sign = "ORBITAL-1"
version = "1.0"
author = "Ibrahim BENKHERFELLAH"

month_names = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin",
           "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    "en": ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December"],
}

messages = {
    "fr": {
        "app.tagline": "Centre de contrôle de missions",
        "nav.dashboard": "Tableau de bord",
        "nav.missions": "Missions",
        "nav.agencies": "Agences",
        "nav.login": "Connexion",
        "nav.logout": "Déconnexion",
        "nav.menu": "Menu",
        "action.new": "Nouvelle mission",
        "action.edit": "Modifier",
        "action.delete": "Supprimer",
        "action.save": "Enregistrer",
        "action.cancel": "Annuler",
        "action.search": "Rechercher",
        "action.reset": "Réinitialiser",
        "action.back": "Retour",
        "mission.code": "Code",
        "mission.name": "Mission",
        "mission.agency": "Agence",
        "mission.status": "Statut",
        "mission.destination": "Destination",
        "mission.launchDate": "Date de tir",
        "mission.crew": "Équipage",
        "mission.budget": "Budget",
        "mission.description": "Description",
        "mission.progress": "Avancement",
        "mission.sheet": "Fiche de mission",
        "mission.countdown": "Compte à rebours",
        "mission.crewCount": "{n} personne(s)",
        "mission.uncrewed": "Vol automatique",
        "mission.control": "Conduite de mission",
        "mission.transitions": "Transitions autorisées depuis {status} :",
        "mission.closed": "Mission close : plus aucune transition possible.",
        "mission.adminOnly": "Réservé au rôle Administrateur.",
        "mission.signInHint": "Connectez-vous avec un compte opérateur pour faire évoluer le statut.",
        "mission.created": "Créée",
        "mission.modified": "Dernière modification",
        "mission.by": "{when} par {who}",
        "mission.revision": "Révision",
        "mission.logbook": "Journal de bord",
        "mission.entries": "{n} entrée(s)",
        "mission.emptyLog": "Journal vide.",
        "mission.confirmDelete": "Supprimer définitivement la mission {code} ?",
        "mission.confirmStatus": "Passer la mission {code} au statut {status} ?",
        "log.level": "Niveau",
        "log.message": "Message",
        "log.placeholder": "Nouvelle entrée du journal",
        "log.add": "Ajouter",
        "unit.days": "jours",
        "unit.d": "j",
        "dashboard.motto": "Chaque tir commence par une checklist.",
        "dashboard.nextLaunch": "Prochain tir",
        "dashboard.noLaunch": "Aucun tir planifié. Ouvrez un dossier de mission pour en programmer un.",
        "dashboard.total": "Missions au catalogue",
        "dashboard.active": "Missions actives",
        "dashboard.success": "Taux de réussite",
        "dashboard.budget": "Budget cumulé",
        "dashboard.upcoming": "Prochains tirs",
        "dashboard.within30": "{n} dans les 30 jours",
        "dashboard.nothingPlanned": "Rien de planifié pour le moment.",
        "dashboard.telemetry": "Télémétrie récente",
        "dashboard.noTelemetry": "Aucune ligne de journal.",
        "dashboard.agencies": "Agences partenaires",
        "dashboard.details": "Détail",
        "dashboard.distribution": "Répartition par statut",
        "agency.country": "Pays",
        "agency.count": "{n} agences partenaires",
        "agency.totalBudget": "Budget cumulé (M€)",
        "agency.share": "Part du portefeuille",
        "agency.new": "Nouvelle agence",
        "agency.editTitle": "Modifier l'agence",
        "agency.name": "Nom",
        "agency.founded": "Année de création",
        "agency.namePlaceholder": "Agence spatiale canadienne",
        "agency.chooseCountry": "Choisir un pays",
        "agency.hasMissions": "Impossible : {n} mission(s) rattachée(s) à cette agence.",
        "agency.confirmDelete": "Supprimer définitivement l'agence {code} ?",
        "rail.callSign": "Indicatif",
        "rail.missions": "Missions",
        "rail.inFlight": "En vol",
        "filter.placeholder": "Code, nom ou description",
        "filter.allMasculine": "Tous",
        "filter.allFeminine": "Toutes",
        "filter.crewed": "Vols habités",
        "list.results": "{n} mission(s)",
        "list.activeFilters": "Filtres actifs",
        "list.empty": "Aucune mission ne correspond à ces critères.",
        "list.page": "Page {n} sur {total}",
        "list.previous": "Préc.",
        "list.next": "Suiv.",
        "list.sortBy": "Trier par",
        "form.editTitle": "Modifier la mission",
        "form.errors": "Le formulaire contient des erreurs. Corrigez les champs signalés ci-dessous.",
        "form.codeHint": "Lettres, chiffres et tirets. Converti en majuscules.",
        "form.namePlaceholder": "Ariane 6 / charge utile Galileo",
        "form.chooseAgency": "Choisir une agence",
        "form.chooseDestination": "Choisir une destination",
        "form.statusHint": "Seules les transitions autorisées sont acceptées en édition.",
        "form.crewHint": "0 pour un vol automatique.",
        "form.budget": "Budget (millions d'euros)",
        "form.descriptionPlaceholder": "Objectifs, profil de vol, contraintes de fenêtre de tir...",
        "error.codeRequired": "Le code est obligatoire.",
        "error.codeFormat": "Entre 3 et 20 caractères : lettres, chiffres et tirets.",
        "error.codeTaken": "Le code mission {code} est déjà utilisé.",
        "error.nameRequired": "Le nom est obligatoire.",
        "error.nameLength": "140 caractères maximum.",
        "error.descriptionLength": "2000 caractères maximum.",
        "error.agency": "Choisissez une agence.",
        "error.status": "Choisissez un statut.",
        "error.destination": "Choisissez une destination.",
        "error.launchDate": "La date de tir est obligatoire.",
        "error.crewNegative": "L'équipage ne peut pas être négatif.",
        "error.crewMax": "12 membres d'équipage au maximum.",
        "error.crewInteger": "Nombre entier attendu.",
        "error.budgetPositive": "Le budget doit être positif.",
        "error.budgetNumber": "Nombre attendu.",
        "error.budgetMax": "Montant trop grand : 9 999 999 999,99 au maximum.",
        "error.plannedPast": "Une mission planifiée doit décoller à une date future.",
        "error.completedFuture": "Une mission terminée ne peut pas avoir une date de tir à venir.",
        "error.transition": "Transition interdite : {current} -> {target}",
        "error.unknownStatus": "Statut inconnu.",
        "error.logLevel": "Niveau inconnu.",
        "error.logMessage": "Le message doit faire entre 1 et 500 caractères.",
        "error.missionNotFound": "Mission introuvable : #{id}",
        "error.agencyNotFound": "Agence introuvable : #{id}",
        "error.agencyCodeFormat": "Entre 2 et 12 caractères : lettres, chiffres et tirets.",
        "error.agencyCodeTaken": "Le code agence {code} est déjà utilisé.",
        "error.agencyNameLength": "120 caractères maximum.",
        "error.country": "Choisissez un pays de la liste.",
        "error.foundedYear": "Année entre 1900 et {max} attendue.",
        "error.notFoundTitle": "Introuvable",
        "error.lostLabel": "Signal perdu",
        "error.lostImage": "Un astronaute dérive dans l'espace, son câble coupé",
        "error.lostText": "Attention, vous vous êtes égaré : la page que vous essayez de charger "
                          "n'existe pas ! Nos radars ont balayé tout le système solaire, deux fois, "
                          "sans en trouver la moindre trace. Soit vous avez inventé cette adresse, "
                          "soit elle a été aspirée par un trou noir. Dans les deux cas, le centre "
                          "de contrôle décline toute responsabilité.",
        "error.seeMissions": "Voir les missions",
        "error.deniedTitle": "Accès refusé",
        "error.deniedText": "Votre compte n'a pas les droits requis pour cette action. Les écritures "
                            "demandent le rôle Opérateur, les suppressions le rôle Administrateur.",
        "error.switchAccount": "Changer de compte",
        "error.backToMissions": "Retour aux missions",
        "error.serverTitle": "Anomalie",
        "error.serverHeading": "Anomalie serveur",
        "error.serverText": "Le traitement a échoué. Réessayez dans un instant.",
        "flash.created": "Mission {code} créée.",
        "flash.updated": "Mission {code} mise à jour.",
        "flash.status": "{code} : {status}",
        "flash.deleted": "Mission supprimée.",
        "flash.logAdded": "Entrée ajoutée au journal.",
        "flash.agencyCreated": "Agence {code} créée.",
        "flash.agencyUpdated": "Agence {code} modifiée.",
        "flash.agencyDeleted": "Agence supprimée.",
        "login.username": "Identifiant",
        "login.password": "Mot de passe",
        "login.submit": "Se connecter",
        "login.error": "Identifiant ou mot de passe incorrect.",
        "login.loggedOut": "Session fermée.",
        "login.hint": "Comptes de démonstration",
        "login.back": "Retour au tableau de bord",
        "Role.ADMIN": "Administrateur",
        "Role.OPERATOR": "Opérateur",
        "Role.VIEWER": "Observateur",
        "footer.render": "Rendu en",
        "footer.desktop": "Bureau",
        "footer.mobile": "Mobile",
    },
    "en": {
        "app.tagline": "Mission control center",
        "nav.dashboard": "Dashboard",
        "nav.missions": "Missions",
        "nav.agencies": "Agencies",
        "nav.login": "Sign in",
        "nav.logout": "Sign out",
        "nav.menu": "Menu",
        "action.new": "New mission",
        "action.edit": "Edit",
        "action.delete": "Delete",
        "action.save": "Save",
        "action.cancel": "Cancel",
        "action.search": "Search",
        "action.reset": "Reset",
        "action.back": "Back",
        "mission.code": "Code",
        "mission.name": "Mission",
        "mission.agency": "Agency",
        "mission.status": "Status",
        "mission.destination": "Destination",
        "mission.launchDate": "Launch date",
        "mission.crew": "Crew",
        "mission.budget": "Budget",
        "mission.description": "Description",
        "mission.progress": "Progress",
        "mission.sheet": "Mission sheet",
        "mission.countdown": "Countdown",
        "mission.crewCount": "{n} crew member(s)",
        "mission.uncrewed": "Uncrewed flight",
        "mission.control": "Mission control",
        "mission.transitions": "Allowed transitions from {status}:",
        "mission.closed": "Mission closed: no further transition possible.",
        "mission.adminOnly": "Administrator role only.",
        "mission.signInHint": "Sign in with an operator account to change the status.",
        "mission.created": "Created",
        "mission.modified": "Last modified",
        "mission.by": "{when} by {who}",
        "mission.revision": "Revision",
        "mission.logbook": "Logbook",
        "mission.entries": "Entries: {n}",
        "mission.emptyLog": "Empty logbook.",
        "mission.confirmDelete": "Delete mission {code} permanently?",
        "mission.confirmStatus": "Move mission {code} to {status}?",
        "log.level": "Level",
        "log.message": "Message",
        "log.placeholder": "New logbook entry",
        "log.add": "Add",
        "unit.days": "days",
        "unit.d": "d",
        "dashboard.motto": "Every launch starts with a checklist.",
        "dashboard.nextLaunch": "Next launch",
        "dashboard.noLaunch": "No launch planned. Open a mission file to schedule one.",
        "dashboard.total": "Missions on file",
        "dashboard.active": "Active missions",
        "dashboard.success": "Success rate",
        "dashboard.budget": "Total budget",
        "dashboard.upcoming": "Upcoming launches",
        "dashboard.within30": "{n} in the next 30 days",
        "dashboard.nothingPlanned": "Nothing planned for now.",
        "dashboard.telemetry": "Recent telemetry",
        "dashboard.noTelemetry": "No log entries.",
        "dashboard.agencies": "Partner agencies",
        "dashboard.details": "Details",
        "dashboard.distribution": "Breakdown by status",
        "agency.country": "Country",
        "agency.count": "{n} partner agencies",
        "agency.totalBudget": "Total budget (M€)",
        "agency.share": "Portfolio share",
        "agency.new": "New agency",
        "agency.editTitle": "Edit agency",
        "agency.name": "Name",
        "agency.founded": "Year founded",
        "agency.namePlaceholder": "Canadian Space Agency",
        "agency.chooseCountry": "Choose a country",
        "agency.hasMissions": "Not possible: {n} mission(s) still linked to this agency.",
        "agency.confirmDelete": "Delete agency {code} permanently?",
        "rail.callSign": "Call sign",
        "rail.missions": "Missions",
        "rail.inFlight": "In flight",
        "filter.placeholder": "Code, name or description",
        "filter.allMasculine": "All",
        "filter.allFeminine": "All",
        "filter.crewed": "Crewed flights",
        "list.results": "{n} mission(s)",
        "list.activeFilters": "Active filters",
        "list.empty": "No mission matches these filters.",
        "list.page": "Page {n} of {total}",
        "list.previous": "Prev.",
        "list.next": "Next",
        "list.sortBy": "Sort by",
        "form.editTitle": "Edit mission",
        "form.errors": "The form contains errors. Fix the fields marked below.",
        "form.codeHint": "Letters, digits and hyphens. Converted to uppercase.",
        "form.namePlaceholder": "Ariane 6 / Galileo payload",
        "form.chooseAgency": "Choose an agency",
        "form.chooseDestination": "Choose a destination",
        "form.statusHint": "Only allowed transitions are accepted when editing.",
        "form.crewHint": "0 for an uncrewed flight.",
        "form.budget": "Budget (million euros)",
        "form.descriptionPlaceholder": "Objectives, flight profile, launch window constraints...",
        "error.codeRequired": "The code is required.",
        "error.codeFormat": "3 to 20 characters: letters, digits and hyphens.",
        "error.codeTaken": "Mission code {code} is already in use.",
        "error.nameRequired": "The name is required.",
        "error.nameLength": "140 characters maximum.",
        "error.descriptionLength": "2000 characters maximum.",
        "error.agency": "Choose an agency.",
        "error.status": "Choose a status.",
        "error.destination": "Choose a destination.",
        "error.launchDate": "The launch date is required.",
        "error.crewNegative": "The crew cannot be negative.",
        "error.crewMax": "12 crew members maximum.",
        "error.crewInteger": "Whole number expected.",
        "error.budgetPositive": "The budget must be positive.",
        "error.budgetNumber": "Number expected.",
        "error.budgetMax": "Amount too large: 9,999,999,999.99 at most.",
        "error.plannedPast": "A planned mission must launch on a future date.",
        "error.completedFuture": "A completed mission cannot have an upcoming launch date.",
        "error.transition": "Forbidden transition: {current} -> {target}",
        "error.unknownStatus": "Unknown status.",
        "error.logLevel": "Unknown level.",
        "error.logMessage": "The message must be 1 to 500 characters long.",
        "error.missionNotFound": "Mission not found: #{id}",
        "error.agencyNotFound": "Agency not found: #{id}",
        "error.agencyCodeFormat": "2 to 12 characters: letters, digits and hyphens.",
        "error.agencyCodeTaken": "Agency code {code} is already in use.",
        "error.agencyNameLength": "120 characters maximum.",
        "error.country": "Choose a country from the list.",
        "error.foundedYear": "Year between 1900 and {max} expected.",
        "error.notFoundTitle": "Not found",
        "error.lostLabel": "Signal lost",
        "error.lostImage": "An astronaut drifting through space with a cut tether",
        "error.lostText": "Careful, you have wandered off course: the page you are trying to load "
                          "does not exist! Our radars swept the entire solar system, twice, without "
                          "finding the slightest trace of it. Either you made this address up, or it "
                          "got swallowed by a black hole. Either way, mission control accepts no "
                          "responsibility.",
        "error.seeMissions": "View missions",
        "error.deniedTitle": "Access denied",
        "error.deniedText": "Your account does not have the rights required for this action. Writing "
                            "requires the Operator role, deleting requires the Administrator role.",
        "error.switchAccount": "Switch account",
        "error.backToMissions": "Back to missions",
        "error.serverTitle": "Error",
        "error.serverHeading": "Server error",
        "error.serverText": "The request failed. Please try again in a moment.",
        "flash.created": "Mission {code} created.",
        "flash.updated": "Mission {code} updated.",
        "flash.status": "{code}: {status}",
        "flash.deleted": "Mission deleted.",
        "flash.logAdded": "Entry added to the logbook.",
        "flash.agencyCreated": "Agency {code} created.",
        "flash.agencyUpdated": "Agency {code} updated.",
        "flash.agencyDeleted": "Agency deleted.",
        "login.username": "Username",
        "login.password": "Password",
        "login.submit": "Sign in",
        "login.error": "Wrong username or password.",
        "login.loggedOut": "Signed out.",
        "login.hint": "Demo accounts",
        "login.back": "Back to dashboard",
        "Role.ADMIN": "Administrator",
        "Role.OPERATOR": "Operator",
        "Role.VIEWER": "Viewer",
        "MissionStatus.DRAFT": "Draft",
        "MissionStatus.PLANNED": "Planned",
        "MissionStatus.LAUNCHED": "In flight",
        "MissionStatus.COMPLETED": "Completed",
        "MissionStatus.ABORTED": "Aborted",
        "Destination.LOW_EARTH_ORBIT": "Low Earth orbit",
        "Destination.MOON": "Moon",
        "Destination.MARS": "Mars",
        "Destination.VENUS": "Venus",
        "Destination.JUPITER": "Jupiter",
        "Destination.DEEP_SPACE": "Deep space",
        "footer.render": "Rendered in",
        "footer.desktop": "Desktop",
        "footer.mobile": "Mobile",
    },
}

messages["fr"].update({f"MissionStatus.{status.value}": text for status, text in status_labels.items()})
messages["fr"].update({f"Destination.{place.value}": text for place, text in destination_labels.items()})


def current_lang(request: Request) -> str:
    """?lang=en sur n'importe quelle adresse change la langue, gardée ensuite en session."""
    session = request.scope.get("session")
    if session is None:
        return "fr"
    requested = request.query_params.get("lang")
    if requested in messages:
        session["lang"] = requested
    return session.get("lang", "fr")


def translator(request: Request):
    """Renvoie la fonction de traduction de la langue courante."""
    lang = current_lang(request)

    def t(key: str, **values) -> str:
        text = messages[lang].get(key, key)
        return text.format(**values) if values else text

    return t


def parse_id(text: str) -> int | None:
    """Identifiant envoyé par un formulaire : un entier positif de taille raisonnable, sinon None.

    isdigit() accepte « ² » que int() refuse : isdecimal() ne garde que de vrais chiffres.
    """
    if not text.isdecimal() or len(text) > 18:
        return None
    return int(text)


def label(t, value: Enum) -> str:
    """Libellé traduit d'un statut, d'une destination ou d'un rôle."""
    return t(f"{type(value).__name__}.{value.value}")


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


def country_name(lang: str, value: str | None) -> str:
    """Les pays sont enregistrés en français : en anglais on prend le nom du fichier de pays."""
    if not value:
        return ""
    return countries.get(value, value) if lang == "en" else value


@pass_context
def country(context, value: str | None) -> str:
    return country_name(context["lang"], value)


@pass_context
def money(context, value: Decimal | None, decimals: int = 2) -> str:
    """Montant en millions : 5 500,00 en français, 5,500.00 en anglais."""
    if value is None:
        return "-"
    text = f"{value:,.{decimals}f}"
    if context["lang"] == "en":
        return text
    return text.replace(",", " ").replace(".", ",")


def current_user(request: Request) -> dict | None:
    session = request.scope.get("session")
    return session.get("user") if session else None


def has_role(user: dict | None, *roles: str) -> bool:
    return user is not None and any(role in user["roles"] for role in roles)


def require_role(request: Request, *roles: str) -> dict:
    """Visiteur anonyme : renvoi vers la connexion. Rôle insuffisant : accès refusé."""
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=401)
    if not has_role(user, *roles):
        raise HTTPException(status_code=403)
    return user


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

templates.env.filters["long_date"] = long_date
templates.env.filters["short_date"] = short_date
templates.env.filters["stamp"] = stamp
templates.env.filters["countdown"] = countdown
templates.env.filters["money"] = money
templates.env.filters["country"] = country