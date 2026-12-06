from typing import Literal

from pydantic import BaseModel, Field


class AdminSetupRequest(BaseModel):
    password: str = Field(min_length=8, max_length=128)


class AdminLoginRequest(BaseModel):
    username: Literal["admin"] = "admin"
    password: str = Field(min_length=1, max_length=128)


class AdminAuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    username: Literal["admin"] = "admin"


class AuthStatusResponse(BaseModel):
    setup_required: bool
    authenticated: bool
