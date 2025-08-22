from fastapi import APIRouter
from app.routes.system_user_controller import router as system_user_router
from app.routes.application_controller import router as application_router
from app.routes.recognition_controller import router as recognition_router
from app.routes.server_keys_controller import router as server_keys_router
from app.routes.user_controller import router as user_router
from app.routes.health_controller import router as health_router
from app.routes.application_group_controller import router as application_groups_router
from app.routes.legacy_routes_controller import router as legacy_router

router = APIRouter()

router.include_router(health_router)
router.include_router(system_user_router)
router.include_router(application_router)
router.include_router(application_groups_router)
router.include_router(server_keys_router)
router.include_router(user_router)
router.include_router(recognition_router)
router.include_router(legacy_router)
