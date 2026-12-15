from fastapi import APIRouter

from app.api.v1.activity import router as activity_router
from app.api.v1.auth import router as auth_router
from app.api.v1.invitations import router as invitations_router
from app.api.v1.me import router as me_router
from app.api.v1.members import router as members_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.universes import router as universes_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(me_router)
router.include_router(organizations_router)
router.include_router(members_router)
router.include_router(invitations_router)
router.include_router(universes_router)
router.include_router(activity_router)
