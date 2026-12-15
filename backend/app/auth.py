"""Password hashing, bearer sessions, and sign-in routes."""

import hashlib
import secrets
from datetime import timedelta

import bcrypt

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import Clock
from app.config import settings
from app.database import get_db
from app.errors import AuthError, BookingError, normalize_phone
from app.hosting import is_production
from app.models import Account, AuthSession
from app.schemas import AccountOut, LoginIn, RegisterIn, SessionOut

_bearer = HTTPBearer(auto_error=False)

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SESSION_DAYS = 14

KITCHEN_ROLES = {"staff", "admin", "superadmin"}


def hash_password(password: str) -> str:
    """One-way salted scrypt. The plaintext is not stored and cannot be reversed."""
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(password.encode(), stored.encode())
        except (ValueError, TypeError):
            return False
    try:
        scheme, n_text, r_text, p_text, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        check = hashlib.scrypt(
            password.encode(),
            salt=bytes.fromhex(salt),
            n=int(n_text),
            r=int(r_text),
            p=int(p_text),
            dklen=32,
            maxmem=64 * 1024 * 1024,
        )
    except (ValueError, TypeError):
        return False
    return secrets.compare_digest(check.hex(), digest)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def account_out(account: Account) -> AccountOut:
    return AccountOut(id=account.id, name=account.name, phone=account.phone, role=account.role)


def issue_session(session: Session, account: Account, clock: Clock) -> SessionOut:
    token = secrets.token_urlsafe(32)
    now = clock.now()
    session.add(
        AuthSession(
            token_hash=_hash_token(token),
            account_id=account.id,
            created_at=now,
            expires_at=now + timedelta(days=_SESSION_DAYS),
        )
    )
    session.flush()
    return SessionOut(token=token, account=account_out(account))


def get_clock(request: Request) -> Clock:
    return request.app.state.clock


def get_current_account(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Account:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthError("Sign in to continue.", 401)
    row = db.scalar(select(AuthSession).where(AuthSession.token_hash == _hash_token(credentials.credentials)))
    if row is None:
        raise AuthError("Sign in to continue.", 401)
    account = db.get(Account, row.account_id)
    if account is None:
        raise AuthError("Sign in to continue.", 401)
    if row.expires_at <= request.app.state.clock.now():
        db.delete(row)
        db.commit()
        raise AuthError("Sign in to continue.", 401)
    return account


def optional_account(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Account | None:
    if credentials is None:
        return None
    return get_current_account(request, credentials, db)


def require_customer(account: Account = Depends(get_current_account)) -> Account:
    if account.role != "customer":
        raise AuthError("Sign in with a customer account to book an event.", 403)
    return account


def require_kitchen(account: Account = Depends(get_current_account)) -> Account:
    if account.role not in KITCHEN_ROLES:
        raise AuthError("You do not have access to that.", 403)
    return account


def login_key(value: str) -> str:
    """Phone numbers stay 10 digits. Usernames are stored lowercased."""
    text = value.strip()
    compact = "".join(ch for ch in text if ch not in " ()-")
    if compact.startswith("+"):
        compact = compact[1:]
    if compact.isdigit():
        return normalize_phone(text)
    return text.lower()


def _find_account(db: Session, identifier: str) -> Account | None:
    key = login_key(identifier)
    if not key:
        return None
    return db.scalar(select(Account).where(Account.phone == key))


def register_customer(db: Session, payload: RegisterIn, clock: Clock) -> SessionOut:
    phone = normalize_phone(payload.phone)
    existing = db.scalar(select(Account).where(Account.phone == phone))
    if existing is not None:
        raise AuthError("An account with this mobile number already exists.", 400)
    account = Account(
        name=payload.name.strip(),
        phone=phone,
        role="customer",
        password_hash=hash_password(payload.password),
        created_at=clock.now(),
    )
    db.add(account)
    db.flush()
    return issue_session(db, account, clock)


def login_account(db: Session, payload: LoginIn, clock: Clock) -> SessionOut:
    try:
        account = _find_account(db, payload.identifier) if payload.identifier else None
    except BookingError:
        account = None
    if account is None or not verify_password(payload.password, account.password_hash):
        raise AuthError("The username or password is not right.", 401)
    return issue_session(db, account, clock)


def logout_account(db: Session, token: str) -> None:
    row = db.scalar(select(AuthSession).where(AuthSession.token_hash == _hash_token(token)))
    if row is not None:
        db.delete(row)


def _ensure_account(
    db: Session,
    *,
    phone: str,
    name: str,
    role: str,
    password: str,
    clock: Clock,
) -> None:
    existing = db.scalar(select(Account).where(Account.phone == phone))
    if existing is not None:
        return
    db.add(
        Account(
            name=name,
            phone=phone,
            role=role,
            password_hash=hash_password(password),
            created_at=clock.now(),
        )
    )


def seed_accounts(db: Session, clock: Clock) -> None:
    """Create missing local accounts. Stored passwords are left as they are.

    Production creates superadmin and admin only. Staff and the demo customer
    stay off the public site.
    """
    _ensure_account(
        db,
        phone=settings.auth_superadmin_login.strip().lower(),
        name=settings.auth_superadmin_name.strip() or "superadmin",
        role="superadmin",
        password=settings.auth_superadmin_password,
        clock=clock,
    )
    _ensure_account(
        db,
        phone=normalize_phone(settings.auth_admin_phone),
        name="Admin",
        role="admin",
        password=settings.auth_admin_password,
        clock=clock,
    )
    if is_production():
        return
    _ensure_account(
        db,
        phone=normalize_phone(settings.auth_staff_phone),
        name="Staff",
        role="staff",
        password=settings.auth_staff_password,
        clock=clock,
    )
    _ensure_account(
        db,
        phone=normalize_phone(settings.auth_customer_phone),
        name=settings.auth_customer_name.strip() or "Demo Customer",
        role="customer",
        password=settings.auth_customer_password,
        clock=clock,
    )

