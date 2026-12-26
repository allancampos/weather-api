from fastapi import APIRouter

from app.api.v1 import auth, favourites, health, history, users, weather

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(weather.router)
router.include_router(favourites.router)
router.include_router(history.router)
router.include_router(auth.router)
router.include_router(users.router)
