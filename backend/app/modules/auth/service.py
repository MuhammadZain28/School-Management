import base64
import hashlib
import hmac
import secrets
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import unit_of_work
from app.core.deps import actor_for_token, token_hash
from app.core.errors import DomainError
from app.modules.auth.models import AdminCredential, AdminSession

PASSWORD_ITERATIONS = 310_000
SESSION_LIFETIME = timedelta(hours=12)


def _password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PASSWORD_ITERATIONS)
    return "$".join(
        (
            "pbkdf2_sha256",
            str(PASSWORD_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode(),
            base64.urlsafe_b64encode(digest).decode(),
        )
    )


def _verify_password(password: str, stored_hash: str) -> bool:
    algorithm, iterations, salt_text, digest_text = stored_hash.split("$", maxsplit=3)
    if algorithm != "pbkdf2_sha256":
        raise ValueError("Unsupported administrator password hash.")
    salt = base64.urlsafe_b64decode(salt_text)
    expected = base64.urlsafe_b64decode(digest_text)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, int(iterations))
    return hmac.compare_digest(actual, expected)


def _issue_session(session: Session) -> str:
    now = clock.now()
    session.execute(delete(AdminSession).where(AdminSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    session.add(
        AdminSession(
            token_hash=token_hash(token),
            admin_id=1,
            expires_at=now + SESSION_LIFETIME,
        )
    )
    return token


def setup_admin(password: str) -> str:
    password_hash = _password_hash(password)
    with unit_of_work() as session:
        inserted_id = session.execute(
            insert(AdminCredential)
            .values(id=1, password_hash=password_hash)
            .on_conflict_do_nothing(index_elements=[AdminCredential.id])
            .returning(AdminCredential.id)
        ).scalar_one_or_none()
        if inserted_id is None:
            raise DomainError(
                code="ADMIN_ALREADY_CONFIGURED",
                message="The administrator account has already been set up.",
                status_code=409,
            )
        return _issue_session(session)


def login(username: str, password: str) -> str:
    with unit_of_work() as session:
        credential = session.get(AdminCredential, 1)
        if credential is None:
            raise DomainError(
                code="ADMIN_SETUP_REQUIRED",
                message="Set up the administrator account before signing in.",
                status_code=409,
            )
        if username != "admin" or not _verify_password(password, credential.password_hash):
            raise DomainError(
                code="UNAUTHORIZED",
                message="Invalid username or password.",
                status_code=401,
            )
        return _issue_session(session)


def logout(token: str) -> None:
    with unit_of_work() as session:
        session.execute(delete(AdminSession).where(AdminSession.token_hash == token_hash(token)))


def status(token: str | None) -> tuple[bool, bool]:
    with unit_of_work() as session:
        setup_required = session.get(AdminCredential, 1) is None
    return setup_required, actor_for_token(token) is not None
