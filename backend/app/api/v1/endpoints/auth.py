from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db_session
from app.schemas.auth import (
    AuthResponse,
    GoogleLoginRequest,
    LoginChallengeResponse,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    UserProfile,
    VerifyOtpRequest,
)
from app.services.auth import auth_service

router = APIRouter()


@router.post("/register", response_model=UserProfile, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
) -> UserProfile:
    user = await auth_service.register_user(
        session,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    return auth_service.serialize_user(user)


@router.post("/login", response_model=LoginChallengeResponse)
async def login(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> LoginChallengeResponse:
    return await auth_service.create_login_challenge(
        session,
        email=payload.email,
        password=payload.password,
    )


@router.post("/verify-otp", response_model=AuthResponse)
async def verify_otp(
    payload: VerifyOtpRequest,
    session: AsyncSession = Depends(get_db_session),
    user_agent: str = Header(default="web", alias="User-Agent"),
) -> AuthResponse:
    return await auth_service.verify_login_challenge(
        session,
        challenge_id=payload.challenge_id,
        otp_code=payload.otp_code,
        issued_for=user_agent[:64],
    )


@router.post("/refresh", response_model=AuthResponse)
async def refresh(
    payload: RefreshTokenRequest,
    session: AsyncSession = Depends(get_db_session),
    user_agent: str = Header(default="web", alias="User-Agent"),
) -> AuthResponse:
    return await auth_service.refresh_tokens(
        session,
        refresh_token=payload.refresh_token,
        issued_for=user_agent[:64],
    )


@router.post("/google", response_model=AuthResponse)
async def google_login(
    payload: GoogleLoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    return await auth_service.authenticate_google_id_token(
        session,
        id_token_value=payload.id_token,
    )


@router.get("/me", response_model=UserProfile)
async def me(current_user=Depends(get_current_user)) -> UserProfile:
    return auth_service.serialize_user(current_user)
