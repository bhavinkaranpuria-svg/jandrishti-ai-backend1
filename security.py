from fastapi import Header, HTTPException, status
from app.core.config import settings


def require_admin_key(x_admin_api_key: str | None = Header(default=None)) -> None:
    """Protect sensitive import operations when an admin key is configured."""
    if settings.app_env == "production" or not settings.demo_mode:
        if not settings.admin_api_key:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                                detail="Admin API key is not configured")
        if x_admin_api_key != settings.admin_api_key:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Invalid or missing admin API key")
