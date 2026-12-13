"""Password hashing, bearer sessions, and sign-in routes."""

import hashlib
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import Clock
from app.config import settings
from app.database import get_db
from app.errors import BookingError, normalize_phone
from app.hosting import is_production
from app.models import Account, AuthSession
from app.schemas import AccountOut, LoginIn, RegisterIn, SessionOut

router = APIRouter(prefix="/auth", tags=["auth"])
_bearer = HTTPBearer(auto_error=False)

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SESSION_DAYS = 14

KITCHEN_ROLES = {"staff", "admin", "superadmin"}


def hash_password(password: str) -> str:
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
        raise BookingError("Sign in to continue.", 401)
    row = db.scalar(select(AuthSession).where(AuthSession.token_hash == _hash_token(credentials.credentials)))
    if row is None:
        raise BookingError("Sign in to continue.", 401)
    account = db.get(Account, row.account_id)
    if account is None:
        raise BookingError("Sign in to continue.", 401)
    if row.expires_at <= request.app.state.clock.now():
        db.delete(row)
        db.commit()
        raise BookingError("Sign in to continue.", 401)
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
        raise BookingError("Sign in with a customer account to book an event.", 403)
    return account


def require_kitchen(account: Account = Depends(get_current_account)) -> Account:
    if account.role not in KITCHEN_ROLES:
        raise BookingError("You do not have access to that.", 403)
    return account


def _find_account(db: Session, phone: str, role: str) -> Account | None:
    if role == "superadmin":
        key = phone.strip().lower()
    else:
        key = normalize_phone(phone)
    return db.scalar(select(Account).where(Account.phone == key))


def _door_allowed(account: Account, role: str) -> bool:
    if account.role == "superadmin":
        return role == "superadmin"
    if role == "admin" and account.role == "staff":
        return True
    return account.role == role


def register_customer(db: Session, payload: RegisterIn, clock: Clock) -> SessionOut:
    phone = normalize_phone(payload.phone)
    existing = db.scalar(select(Account).where(Account.phone == phone))
    if existing is not None:
        raise BookingError("An account with this mobile number already exists.")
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
        account = _find_account(db, payload.phone, payload.role)
    except BookingError:
        account = None
    if account is None or not verify_password(payload.password, account.password_hash):
        raise BookingError("The mobile number or password is not right.", 401)
    if not _door_allowed(account, payload.role):
        if account.role == "superadmin":
            raise BookingError("That sign-in is not available here.", 401)
        if account.role == "customer":
            raise BookingError("Use the customer sign-in for this account.", 401)
        raise BookingError("Use the admin sign-in for this account.", 401)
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


@router.post("/register", response_model=SessionOut)
def register(payload: RegisterIn, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)) -> SessionOut:
    result = register_customer(db, payload, clock)
    db.commit()
    return result


@router.post("/login", response_model=SessionOut)
def login(payload: LoginIn, db: Session = Depends(get_db), clock: Clock = Depends(get_clock)) -> SessionOut:
    result = login_account(db, payload, clock)
    db.commit()
    return result


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    del account
    if credentials is not None:
        logout_account(db, credentials.credentials)
        db.commit()
    return {"ok": True}


@router.get("/me", response_model=AccountOut)
def me(account: Account = Depends(get_current_account)) -> AccountOut:
    return account_out(account)
