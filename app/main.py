"""Application Orbital : centre de contrôle de missions spatiales."""

import os
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from . import api, mission_pages, pages
from .database import create_tables, seed_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    seed_if_empty()
    yield


app = FastAPI(
    title="Orbital API",
    description="Centre de contrôle de missions spatiales.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def measure_time(request: Request, call_next):
    """Note l'heure d'arrivée de la requête, pour le « Rendu en N ms » du pied de page.

    Au passage, interdit au navigateur de garder le CSS et le JS en cache :
    une modification de style se voit dès le rechargement de la page.
    """
    request.state.started = perf_counter()
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("ORBITAL_SECRET_KEY", "orbital-developpement"),
)

app.add_exception_handler(StarletteHTTPException, pages.http_error)
app.add_exception_handler(Exception, pages.server_error)

app.mount("/static/css", StaticFiles(directory="templates/css"), name="css")
app.mount("/static/js", StaticFiles(directory="templates/js"), name="js")

app.include_router(pages.router)
app.include_router(mission_pages.router)
app.include_router(api.router)