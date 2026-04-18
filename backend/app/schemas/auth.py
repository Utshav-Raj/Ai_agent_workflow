from datetime import datetime

from pydantic import EmailStr, Field

from app.models.enums import UserRole
from app.schemas.common import BaseSchema


class RegisterRequest(BaseSchema):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseSchema):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class VerifyOtpRequest(BaseSchema):
    challenge_id: str
    otp_code: str = Field(min_length=6, max_length=6)


class RefreshTokenRequest(BaseSchema):
    refresh_token: str


class GoogleLoginRequest(BaseSchema):
    id_token: str


class UserProfile(BaseSchema):
    id: str
    role: UserRole
    masked_email: str


class TokenBundle(BaseSchema):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    access_token_expires_in: int
    refresh_token_expires_in: int


class LoginChallengeResponse(BaseSchema):
    challenge_id: str
    masked_email: str
    expires_at: datetime


class AuthResponse(BaseSchema):
    user: UserProfile
    tokens: TokenBundle
