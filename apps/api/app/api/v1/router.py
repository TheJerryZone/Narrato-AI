from fastapi import APIRouter

from app.api.v1.activity import router as activity_router
from app.api.v1.me import router as me_router
from app.api.v1.universes import router as universes_router

router = APIRouter(prefix="/api/v1")
router.include_router(me_router)
router.include_router(universes_router)
router.include_router(activity_router)
