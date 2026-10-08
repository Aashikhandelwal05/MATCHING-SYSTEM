"""API key security dependency using constant-time comparison."""
from __future__ import annotations

import secrets
from typing import Optional

from fastapi import Header, HTTPException, status


from app.config import settings


async def require_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> str:
    """FastAPI dependency: validates X-API-Key header with constant-time compare.
    
    Returns 401 for both missing and wrong keys so as not to leak information.
    """
    # Treat missing header same as wrong key
    if x_api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Provide the X-API-Key header.",
        )
    if not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
        )
    return x_api_key
