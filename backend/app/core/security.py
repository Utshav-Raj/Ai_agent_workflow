from datetime import UTC, datetime, timedelta
from uuid import uuid4
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def hash_otp_code(code: str) -> str:
    return pwd_context.hash(code)


def verify_otp_code(code: str, hashed_code: str) -> bool:
    return pwd_context.verify(code, hashed_code)


def generate_otp_code() -> str:
    return f"{uuid4().int % 1_000_000:06d}"


def _create_token(
    subject: str,
    token_type: str,
    role: str,
    expires_delta: timedelta,
    jti: str | None = None,
) -> str:
    settings = get_settings()
    expire = datetime.now(UTC) + expires_delta
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "role": role,
        "jti": jti or str(uuid4()),
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(subject: str, role: str, expires_delta: timedelta | None = None) -> str:
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type="access",
        role=role,
        expires_delta=expires_delta or timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(subject: str, role: str, jti: str, expires_delta: timedelta | None = None) -> str:
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type="refresh",
        role=role,
        expires_delta=expires_delta or timedelta(days=settings.refresh_token_expire_days),
        jti=jti,
    )


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Invalid token") from exc
    if expected_type and payload.get("type") != expected_type:
        raise ValueError("Invalid token type")
    return payload
