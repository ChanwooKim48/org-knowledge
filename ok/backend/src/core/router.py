from fastapi import APIRouter

api_v1_router = APIRouter(prefix="/api/v1")


@api_v1_router.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
