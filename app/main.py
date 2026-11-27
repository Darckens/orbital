"""Application Orbital : centre de contrôle de missions spatiales."""

from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from . import errors
from .config import secret_key
from .database import create_tables
from .routers import agencies, auth, dashboard, missions
from .routers.api import router as api_router
from .seed import seed_if_empty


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


app.add_middleware(SessionMiddleware, secret_key=secret_key)

app.add_exception_handler(StarletteHTTPException, errors.http_error)
app.add_exception_handler(Exception, errors.server_error)

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(dashboard.router)
app.include_router(agencies.router)
app.include_router(auth.router)
app.include_router(missions.router)
app.include_router(api_router)
