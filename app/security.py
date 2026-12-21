import os
from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()

SESSION_SECRET = os.getenv("SESSION_SECRET", "dev-only-change-me-in-production")
APP_ENV = os.getenv("APP_ENV", "development").lower()
IS_HTTPS = APP_ENV == "production"


def hash_password(plain_password: str) -> str:
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    return password_hasher.verify(plain_password, password_hash)
