import hashlib
import hmac
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import Depends, Header, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.db import unit_of_work
from app.core.errors import DomainError
from app.modules.auth.models import AdminSession


@dataclass(frozen=True)
class Actor:
    """Administrator identity used in audit contexts."""

    id: str = "system"
    name: str = "Administrator"


@dataclass(frozen=True)
class ActionContext:
    """Context passed to mutating service functions."""

    actor: Actor
    source: Literal["ui", "voice", "system"] = "ui"
    voice_command_id: int | None = None


def token_hash(token: str) -> str:
    """Hash opaque bearer tokens before storing or looking them up."""
    return hashlib.sha256(token.encode()).hexdigest()


def get_bearer_token(authorization: str | None) -> str | None:
    if authorization is None:
        return None
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token:
        return None
    return token


def actor_for_token(token: str | None) -> Actor | None:
    if not token:
        return None
    with unit_of_work() as session:
        session_hash = session.scalar(
            select(AdminSession.token_hash).where(
                AdminSession.token_hash == token_hash(token),
                AdminSession.expires_at > clock.now(),
            )
        )
    return Actor(id="admin", name="Administrator") if session_hash is not None else None


def get_actor(
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> Actor:
    """Resolve the single administrator from an active bearer session."""
    actor = actor_for_token(get_bearer_token(authorization))
    if actor is None:
        raise DomainError(
            code="UNAUTHORIZED",
            message="Sign in to access the school management system.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return actor


def get_action_context(actor: Actor = Depends(get_actor)) -> ActionContext:
    """Build default UI ActionContext for router endpoints."""
    return ActionContext(actor=actor, source="ui", voice_command_id=None)


def require_api_secret(
    x_app_secret: str | None = Header(default=None, alias="X-App-Secret"),
) -> None:
    """Validate X-App-Secret in Mode A when API_SECRET is configured."""
    if not settings.API_SECRET:
        return
    if x_app_secret is None or not hmac.compare_digest(x_app_secret, settings.API_SECRET):
        raise DomainError(
            code="UNAUTHORIZED",
            message="Missing or invalid application secret.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


def write_audit_log(
    session: Session,
    ctx: ActionContext,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Insert an audit_log entry inside the active transaction."""
    import json

    payload = dict(details or {})
    payload.setdefault("actor_id", ctx.actor.id)
    session.execute(
        text(
            """
            INSERT INTO audit_log (occurred_at, action, entity_type, entity_id, details, source, voice_command_id)
            VALUES (:occurred_at, :action, :entity_type, :entity_id, CAST(:details AS jsonb), :source, :voice_command_id)
            """
        ),
        {
            "occurred_at": clock.now(),
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "details": json.dumps(payload),
            "source": ctx.source,
            "voice_command_id": ctx.voice_command_id,
        },
    )
