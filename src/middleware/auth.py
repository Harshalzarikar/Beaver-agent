"""
API-key authentication.

Protected routes accept `X-API-Key` when `API_KEY` is configured.
If `API_KEY` is empty, requests are allowed only while `DEBUG` is true.
"""

from typing import Optional

from fastapi import Header, HTTPException

from src.config import settings
from src.utils.logger import get_logger

logger = get_logger(__name__)


def verify_api_key(x_api_key: Optional[str] = Header(default=None)) -> Optional[str]:
    """
    Returns a caller id when the request is allowed.

    "system_api" means the shared server API key was presented.
    None means local debug mode with no API key configured.
    """
    if settings.api_key:
        if x_api_key == settings.api_key:
            return "system_api"
        raise HTTPException(
            status_code=401,
            detail="Unauthorized. Provide a valid X-API-Key header.",
        )

    if settings.debug:
        logger.debug("API_KEY unset and DEBUG=true — allowing unauthenticated request")
        return None

    raise HTTPException(
        status_code=401,
        detail="Unauthorized. Configure API_KEY, or set DEBUG=true for local use.",
    )
