"""Gestion des erreurs : connexion requise, accès refusé, page introuvable et erreur serveur."""

import logging
from http import HTTPStatus

from fastapi import Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse, RedirectResponse

from .templating import templates

logger = logging.getLogger("orbital")

# Adresses techniques : leurs erreurs restent en JSON, sans page HTML.
plain_paths = ("/api", "/static", "/docs", "/redoc", "/openapi.json", "/health")


def render_error(request: Request, kind: str, status_code: int,
                 reason: str | None = None, page_title: str | None = None):
    return templates.TemplateResponse(
        request=request,
        name="pages/erreur.html",
        context={"kind": kind, "reason": reason, "page_title": page_title},
        status_code=status_code,
    )


def to_login(request: Request):
    if request.method == "GET":
        request.session["next"] = request.url.path
    return RedirectResponse(url="/login", status_code=303)


async def http_error(request: Request, exc):
    """Page protégée sans connexion : renvoi vers la connexion. Adresse inconnue : page 404 du site."""
    if request.url.path.startswith(plain_paths):
        return await http_exception_handler(request, exc)
    if exc.status_code == 401:
        return to_login(request)
    if exc.status_code == 403:
        return render_error(request, "denied", 403, page_title="error.deniedTitle")
    if exc.status_code in (404, 405):
        # 405 : adresse d'une action (déconnexion, suppression...) ouverte directement dans le navigateur
        phrases = (HTTPStatus.NOT_FOUND.phrase, HTTPStatus.METHOD_NOT_ALLOWED.phrase)
        reason = None if exc.detail in phrases else exc.detail
        return render_error(request, "404", exc.status_code, reason=reason, page_title="error.notFoundTitle")
    return await http_exception_handler(request, exc)


async def server_error(request: Request, exc: Exception):
    """Le détail technique part dans la console du serveur, jamais sur la page."""
    logger.exception("Erreur non gérée sur %s", request.url.path)
    if request.url.path.startswith(plain_paths):
        return JSONResponse({"detail": "Internal Server Error"}, status_code=500)
    return render_error(request, "500", 500, page_title="error.serverTitle")
