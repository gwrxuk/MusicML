"""API v1 router configuration."""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, videos, search, users

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"],
)
api_router.include_router(
    users.router,
    prefix="/users",
    tags=["Users"],
)
api_router.include_router(
    videos.router,
    prefix="/videos",
    tags=["Videos"],
)
api_router.include_router(
    search.router,
    prefix="/search",
    tags=["Search"],
)

