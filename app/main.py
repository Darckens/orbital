"""Application Orbital : centre de contrôle de missions spatiales."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .database import create_tables
from .routers import agencies, missions, system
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

app.mount("/static", StaticFiles(directory="templates"), name="static")

app.include_router(system.router)
app.include_router(agencies.router)
app.include_router(missions.router)