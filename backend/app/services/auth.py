from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.email import email_service
from app.core.encryption import encryption_service
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_otp_code,
    hash_otp_code,
    hash_password,
    verify_otp_code,
    verify_password,
)
from app.core.utils import mask_email
from app.models.enums import UserRole
from app.models.user import OtpChallenge, RefreshSession, User
from app.schemas.auth import AuthResponse, LoginChallengeResponse, TokenBundle, UserProfile

logger = logging.getLogger(__name__)


class AuthService:
    async def register_user(
        self,
        session: AsyncSession,
        *,
        full_name: str,
        email: str,
        password: str,
        role: UserRole = UserRole.general_user,
    ) -> User:
        email_hash = encryption_service.digest(email)
        existing_user = await session.scalar(select(User).where(User.email_hash == email_hash))
        if existing_user is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        user = User(
            email_hash=email_hash,
            email_encrypted=encryption_service.encrypt(email),
            full_name_encrypted=encryption_service.encrypt(full_name),
            password_hash=hash_password(password),
            role=role,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user

    async def create_login_challenge(
        self,
        session: AsyncSession,
        *,
        email: str,
        password: str,
    ) -> LoginChallengeResponse:
        email_hash = encryption_service.digest(email)
        user = await session.scalar(select(User).where(User.email_hash == email_hash))
        if user is None or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

        otp_code = generate_otp_code()
        expires_at = datetime.now(UTC) + timedelta(minutes=5)
        challenge = OtpChallenge(
            user_id=user.id,
            code_hash=hash_otp_code(otp_code),
            masked_destination=mask_email(email),
            expires_at=expires_at,
        )
        session.add(challenge)
        await session.commit()
        await session.refresh(challenge)

        await email_service.send_email(
            recipient=email,
            subject="Your DeepFrog login OTP",
            body=(
                "Your one-time password is "
                f"{otp_code}. It expires in 5 minutes.\n\n"
                "If you did not request this login, you can ignore this email."
            ),
        )

        return LoginChallengeResponse(
            challenge_id=challenge.id,
            masked_email=challenge.masked_destination,
            expires_at=challenge.expires_at,
        )

    async def verify_login_challenge(
        self,
        session: AsyncSession,
        *,
        challenge_id: str,
        otp_code: str,
        issued_for: str = "web",
    ) -> AuthResponse:
        challenge = await session.scalar(
            select(OtpChallenge)
            .options(selectinload(OtpChallenge.user))
            .where(OtpChallenge.id == challenge_id)
        )
        if challenge is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="OTP challenge not found")
        if challenge.consumed_at is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP already used")
        if challenge.expires_at < datetime.now(UTC):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP expired")
        if challenge.attempt_count >= challenge.max_attempts:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many OTP attempts")
        if not verify_otp_code(otp_code, challenge.code_hash):
            challenge.attempt_count += 1
            await session.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OTP code")

        challenge.consumed_at = datetime.now(UTC)
        challenge.user.last_login_at = datetime.now(UTC)
        response = self._issue_tokens(session, challenge.user, issued_for=issued_for)
        await session.commit()
        return response

    async def refresh_tokens(
        self,
        session: AsyncSession,
        *,
        refresh_token: str,
        issued_for: str = "web",
    ) -> AuthResponse:
        payload = decode_token(refresh_token, expected_type="refresh")
        refresh_session = await session.scalar(
            select(RefreshSession)
            .options(selectinload(RefreshSession.user))
            .where(RefreshSession.token_jti == payload["jti"])
        )
        if refresh_session is None or refresh_session.revoked_at is not None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        if refresh_session.expires_at < datetime.now(UTC):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

        refresh_session.revoked_at = datetime.now(UTC)
        response = self._issue_tokens(session, refresh_session.user, issued_for=issued_for)
        await session.commit()
        return response

    async def bootstrap_admin(self, session: AsyncSession) -> None:
        settings = get_settings()
        email_hash = encryption_service.digest(settings.bootstrap_admin_email)
        existing_admin = await session.scalar(select(User).where(User.email_hash == email_hash))
        if existing_admin is not None:
            return

        admin = User(
            email_hash=email_hash,
            email_encrypted=encryption_service.encrypt(settings.bootstrap_admin_email),
            full_name_encrypted=encryption_service.encrypt(settings.bootstrap_admin_name),
            password_hash=hash_password(settings.bootstrap_admin_password),
            role=UserRole.admin,
        )
        session.add(admin)
        await session.commit()
        logger.info("bootstrapped admin account", extra={"route": "startup"})

    async def authenticate_google_id_token(
        self,
        session: AsyncSession,
        *,
        id_token_value: str,
        issued_for: str = "google_oauth",
    ) -> AuthResponse:
        settings = get_settings()
        if not settings.google_client_id:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Google OAuth is not configured",
            )
        try:
            from google.auth.transport import requests as google_requests
            from google.oauth2 import id_token
        except Exception as exc:  # pragma: no cover
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="google-auth dependency is unavailable",
            ) from exc

        try:
            claims = id_token.verify_oauth2_token(
                id_token_value,
                google_requests.Request(),
                settings.google_client_id,
            )
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google token") from exc

        email = claims["email"]
        full_name = claims.get("name", email.split("@", 1)[0])
        email_hash = encryption_service.digest(email)
        user = await session.scalar(select(User).where(User.email_hash == email_hash))
        if user is None:
            user = User(
                email_hash=email_hash,
                email_encrypted=encryption_service.encrypt(email),
                full_name_encrypted=encryption_service.encrypt(full_name),
                password_hash=hash_password(secrets.token_urlsafe(32)),
                google_subject_encrypted=encryption_service.encrypt(claims["sub"]),
                role=UserRole.general_user,
            )
            session.add(user)
            await session.flush()
        else:
            user.google_subject_encrypted = encryption_service.encrypt(claims["sub"])
        user.last_login_at = datetime.now(UTC)

        response = self._issue_tokens(session, user, issued_for=issued_for)
        await session.commit()
        return response

    def serialize_user(self, user: User) -> UserProfile:
        email = encryption_service.decrypt(user.email_encrypted) or ""
        return UserProfile(id=user.id, role=user.role, masked_email=mask_email(email))

    def _issue_tokens(self, session: AsyncSession, user: User, *, issued_for: str) -> AuthResponse:
        settings = get_settings()
        refresh_jti = secrets.token_hex(16)
        refresh_session = RefreshSession(
            user_id=user.id,
            token_jti=refresh_jti,
            issued_for=issued_for,
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
        )
        access_token = create_access_token(subject=user.id, role=user.role.value)
        refresh_token = create_refresh_token(subject=user.id, role=user.role.value, jti=refresh_jti)
        session.add(refresh_session)
        return AuthResponse(
            user=self.serialize_user(user),
            tokens=TokenBundle(
                access_token=access_token,
                refresh_token=refresh_token,
                access_token_expires_in=settings.access_token_expire_minutes * 60,
                refresh_token_expires_in=settings.refresh_token_expire_days * 24 * 60 * 60,
            ),
        )


auth_service = AuthService()
