"""Local user accounts, stored in the JobMate database.

Passwords are never stored in plain text. Each account keeps a random salt and a
PBKDF2-SHA256 hash of the password, as hex text. The same format was used by the
old data/users.json file, so imported accounts keep working.
"""

import hashlib
import hmac
import re
import secrets

from src.db.database import session_scope
from src.db.repositories import UserRepository

MIN_PASSWORD_LENGTH = 8
PBKDF2_ITERATIONS = 200_000
SALT_BYTES = 16
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UNKNOWN_ACCOUNT_SALT = b"\x00" * SALT_BYTES


def normalise_email(email: str) -> str:
    return email.strip().lower()


def _hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)


def validate_new_account(email: str, password: str) -> None:
    if not EMAIL_PATTERN.match(normalise_email(email)):
        raise ValueError("Enter a valid email address.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")


def create_account(email: str, password: str, database_url: str | None = None) -> None:
    validate_new_account(email, password)
    address = normalise_email(email)
    salt = secrets.token_bytes(SALT_BYTES)

    with session_scope(database_url) as session:
        users = UserRepository(session)
        if users.get_by_email(address) is not None:
            raise ValueError("An account with this email already exists.")
        users.create(
            address,
            password_hash=_hash_password(password, salt).hex(),
            salt=salt.hex(),
        )


def verify_login(email: str, password: str, database_url: str | None = None) -> bool:
    address = normalise_email(email)

    with session_scope(database_url) as session:
        user = UserRepository(session).get_by_email(address)
        stored_hash = user.password_hash if user else None
        stored_salt = user.salt if user else None

    if not stored_hash or not stored_salt:
        # Hash anyway so unknown emails and password-less accounts take about as long.
        _hash_password(password, UNKNOWN_ACCOUNT_SALT)
        return False

    candidate = _hash_password(password, bytes.fromhex(stored_salt))
    return hmac.compare_digest(candidate, bytes.fromhex(stored_hash))
