from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet

from app.core.config import get_settings


def _normalize_key(raw_key: str) -> bytes:
    try:
        if len(raw_key) == 44:
            return raw_key.encode("utf-8")
    except Exception:  # pragma: no cover
        pass
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


class EncryptionService:
    _instance: "EncryptionService | None" = None

    def __new__(cls) -> "EncryptionService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        settings = get_settings()
        self._secret = settings.encryption_key
        self._fernet = Fernet(_normalize_key(settings.encryption_key))
        self._initialized = True

    def encrypt(self, value: str | None) -> str | None:
        if value is None:
            return None
        return self._fernet.encrypt(value.encode("utf-8")).decode("utf-8")

    def decrypt(self, value: str | None) -> str | None:
        if value is None:
            return None
        return self._fernet.decrypt(value.encode("utf-8")).decode("utf-8")

    def encrypt_json(self, value: Any) -> str | None:
        if value is None:
            return None
        return self.encrypt(json.dumps(value, default=str))

    def decrypt_json(self, value: str | None) -> Any:
        if value is None:
            return None
        return json.loads(self.decrypt(value) or "null")

    def digest(self, value: str) -> str:
        payload = f"{self._secret}:{value.strip().lower()}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


encryption_service = EncryptionService()
