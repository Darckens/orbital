"""Error handling: sign-in required, access denied, page not found and server error."""

import logging
from http import HTTPStatus

from fastapi import Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse, RedirectResponse

from .templating import templates

logger = logging.getLogger("orbital")

# Technical addresses: their errors stay in JSON, without an HTML page.
plain_paths = ("/api", "/static", "/docs", "/redoc", "/openapi.json", "/health")


def render_error(request: Request, kind: str, status_code: int,
                 reason: str | None = None, page_title: str | None = None):
    return templates.TemplateResponse(
        request=request,
        name="pages/error.html",
        context={"kind": kind, "reason": reason, "page_title": page_title},
        status_code=status_code,
    )


def to_login(request: Request):
    if request.method == "GET":
        request.session["next"] = request.url.path
    return RedirectResponse(url="/login", status_code=303)


async def http_error(request: Request, exc):
    """Protected page without sign-in: redirect to sign in. Unknown address: the site's 404 page."""
    if request.url.path.startswith(plain_paths):
        return await http_exception_handler(request, exc)
    if exc.status_code == 401:
        return to_login(request)
    if exc.status_code == 403:
        return render_error(request, "denied", 403, page_title="error.deniedTitle")
    if exc.status_code in (404, 405):
        # 405: address of an action (sign out, delete...) opened directly in the browser
        phrases = (HTTPStatus.NOT_FOUND.phrase, HTTPStatus.METHOD_NOT_ALLOWED.phrase)
        reason = None if exc.detail in phrases else exc.detail
        return render_error(request, "404", exc.status_code, reason=reason, page_title="error.notFoundTitle")
    return await http_exception_handler(request, exc)


async def server_error(request: Request, exc: Exception):
    """Technical details go to the server console, never to the page."""
    logger.exception("Unhandled error on %s", request.url.path)
    if request.url.path.startswith(plain_paths):
        return JSONResponse({"detail": "Internal Server Error"}, status_code=500)
    return render_error(request, "500", 500, page_title="error.serverTitle")
