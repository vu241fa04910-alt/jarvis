from fastapi import APIRouter, Response, status

from configuration.settings import get_settings
from database.session import check_db_connection

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
async def health_check(response: Response) -> dict:
    settings = get_settings()
    db_ok, db_error = await check_db_connection()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": {
            "connected": db_ok,
            "error": db_error,
        },
        "security_warnings": (
            ["Default SECRET_KEY is active; replace before production deployment."]
            if settings.is_secret_key_default
            else []
        ),
    }
