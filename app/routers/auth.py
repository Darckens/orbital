"""Session de l'utilisateur : connexion, déconnexion et choix de la langue."""

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlmodel import Session, select

from ..database import get_session
from ..i18n import messages
from ..models import Account
from ..security import verify_password
from ..templating import templates

router = APIRouter(tags=["pages"])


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
    return RedirectResponse(url="/login?deconnecte", status_code=303)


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
