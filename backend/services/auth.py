"""Fail-closed server-side authorization guard for optional private owner routes."""
from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, Request

from ..config import Settings


def require_owner_access(
    request: Request,
    authorization: str | None = Header(default=None),
) -> None:
    """Enforce explicit server-side token gate. Returns 404 when disabled."""
    settings: Settings = request.app.state.settings
    expected = settings.owner_token()
    if not settings.owner_api_enabled or not expected:
        raise HTTPException(status_code=404, detail="Not found")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    provided = authorization[7:].strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=403, detail="Forbidden")
