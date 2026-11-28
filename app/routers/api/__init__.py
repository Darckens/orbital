"""JSON API (automatic documentation at /docs)."""

from fastapi import APIRouter

from . import agencies, missions, system

router = APIRouter()
router.include_router(system.router)
router.include_router(agencies.router)
router.include_router(missions.router)
