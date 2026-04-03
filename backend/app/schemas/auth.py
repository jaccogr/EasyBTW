from pydantic import BaseModel, Field


class MasterPasswordSetup(BaseModel):
    password: str | None = Field(None, min_length=8)
    skip_password: bool = False


class MasterPasswordUnlock(BaseModel):
    password: str


class MasterPasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=8)


class TogglePasswordRequest(BaseModel):
    enable: bool
    password: str | None = None
    current_password: str | None = None


class AuthStatusResponse(BaseModel):
    is_setup: bool
    is_unlocked: bool
    password_required: bool


class MessageResponse(BaseModel):
    message: str
