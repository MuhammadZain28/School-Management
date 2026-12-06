from typing import Annotated

from fastapi import APIRouter, Depends, Header, status

from app.core.deps import Actor, get_actor, get_bearer_token
from app.modules.auth import service
from app.modules.auth.schemas import (
    AdminAuthResponse,
    AdminLoginRequest,
    AdminSetupRequest,
    AuthStatusResponse,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.get("/status", response_model=AuthStatusResponse)
def get_status(
    authorization: Annotated[str | None, Header()] = None,
) -> AuthStatusResponse:
    setup_required, authenticated = service.status(get_bearer_token(authorization))
    return AuthStatusResponse(setup_required=setup_required, authenticated=authenticated)


@router.post("/setup", response_model=AdminAuthResponse, status_code=status.HTTP_201_CREATED)
def setup_admin(payload: AdminSetupRequest) -> AdminAuthResponse:
    token = service.setup_admin(payload.password)
    return AdminAuthResponse(access_token=token)


@router.post("/login", response_model=AdminAuthResponse)
def login(payload: AdminLoginRequest) -> AdminAuthResponse:
    token = service.login(payload.username, payload.password)
    return AdminAuthResponse(access_token=token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    _actor: Annotated[Actor, Depends(get_actor)],
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    token = get_bearer_token(authorization)
    if token is not None:
        service.logout(token)
