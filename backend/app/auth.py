from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import HTTPException, Request

from app.config import PipelineConfig


ROLE_PERMISSIONS: dict[str, set[str]] = {
    "viewer": {"GET"},
    "operator": {"GET", "POST"},
    "admin": {"GET", "POST", "DELETE"},
}


def validate_auth_config(config: PipelineConfig) -> None:
    auth_mode = (config.auth_mode or "api_key").strip().lower()
    if auth_mode != "jwt":
        return

    environment = (config.environment or "dev").strip().lower()
    if environment in {"dev", "local", "test"}:
        return

    secret = config.jwt_secret or ""
    if len(secret) < max(1, int(config.jwt_min_secret_len)):
        raise RuntimeError(
            f"HSIE_JWT_SECRET must be at least {config.jwt_min_secret_len} characters when HSIE_AUTH_MODE=jwt in {environment}"
        )


def issue_access_token(config: PipelineConfig, subject: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=max(1, config.jwt_exp_minutes))).timestamp()),
    }
    return jwt.encode(payload, config.jwt_secret, algorithm="HS256")


def decode_access_token(config: PipelineConfig, token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, config.jwt_secret, algorithms=["HS256"])
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=401, detail="Invalid token payload")
    return payload


def authorize_request(request: Request, config: PipelineConfig) -> dict[str, Any] | None:
    if request.url.path in {"/api/v1/health", "/api/v1/auth/token"}:
        return None

    auth_mode = (config.auth_mode or "api_key").strip().lower()
    if auth_mode == "api_key":
        if not config.api_key_auth_enabled:
            return None
        provided = request.headers.get("x-api-key", "")
        if provided != config.api_key_value:
            raise HTTPException(status_code=401, detail="Invalid or missing API key")
        return {"auth_type": "api_key", "role": "admin"}

    if auth_mode == "jwt":
        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing bearer token")
        token = auth_header.split(" ", 1)[1].strip()
        payload = decode_access_token(config, token)
        role = str(payload.get("role", "viewer"))
        allowed_methods = ROLE_PERMISSIONS.get(role, {"GET"})
        if request.method.upper() not in allowed_methods:
            raise HTTPException(status_code=403, detail=f"Role {role} not allowed for {request.method}")
        return payload

    return None


def require_roles(request: Request, allowed_roles: set[str]) -> None:
    payload = getattr(request.state, "auth_payload", None)
    if payload is None:
        return
    role = str(payload.get("role", "viewer"))
    if role not in allowed_roles:
        raise HTTPException(status_code=403, detail=f"Role {role} is not allowed for this endpoint")
