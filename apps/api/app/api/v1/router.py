from fastapi import APIRouter

from app.api.v1.activity import router as activity_router
from app.api.v1.ai import router as ai_router
from app.api.v1.architect import router as architect_router
from app.api.v1.assets import router as assets_router
from app.api.v1.atlas import router as atlas_router
from app.api.v1.auth import router as auth_router
from app.api.v1.character_ai import router as character_ai_router
from app.api.v1.characters import router as characters_router
from app.api.v1.invitations import router as invitations_router
from app.api.v1.me import router as me_router
from app.api.v1.members import router as members_router
from app.api.v1.motion import router as motion_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.publishing import desk_router, studio_router
from app.api.v1.reading import router as reading_router
from app.api.v1.sound import router as sound_router
from app.api.v1.stories import router as stories_router
from app.api.v1.transfer import router as transfer_router
from app.api.v1.universes import router as universes_router
from app.api.v1.visual import router as visual_router

router = APIRouter(prefix="/api/v1")
router.include_router(auth_router)
router.include_router(me_router)
router.include_router(organizations_router)
router.include_router(members_router)
router.include_router(invitations_router)
router.include_router(universes_router)
router.include_router(architect_router)
router.include_router(atlas_router)
router.include_router(assets_router)
router.include_router(transfer_router)
router.include_router(characters_router)
router.include_router(character_ai_router)
router.include_router(ai_router)
router.include_router(stories_router)
router.include_router(activity_router)
router.include_router(visual_router)
router.include_router(motion_router)
router.include_router(sound_router)
router.include_router(desk_router)
router.include_router(studio_router)
router.include_router(reading_router)
