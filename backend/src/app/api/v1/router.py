from fastapi import APIRouter

from app.api.v1 import actions, auth, chat, documents, health

router = APIRouter(prefix="/api/v1")

router.include_router(auth.router)
router.include_router(chat.router)
router.include_router(documents.router)
router.include_router(actions.router)
router.include_router(health.router)
