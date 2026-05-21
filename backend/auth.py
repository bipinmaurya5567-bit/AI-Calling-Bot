"""
auth.py — API key authentication for protected endpoints.
Key is read from DASHBOARD_API_KEY in .env.
"""

import os
from fastapi import Header, HTTPException, status
from dotenv import load_dotenv

load_dotenv()

_API_KEY = os.getenv("DASHBOARD_API_KEY", "")


def require_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> str:
    """
    FastAPI dependency — raises 401 if the X-API-Key header is missing
    or does not match DASHBOARD_API_KEY.
    """
    if not _API_KEY:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfiguration: DASHBOARD_API_KEY not set.",
        )
    if x_api_key != _API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return x_api_key
