from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth import (
    _bearer,
    account_out,
    get_clock,
    get_current_account,
    login_account,
    logout_account,
    register_customer,
)
from app.clock import Clock
from app.config import settings
from app.database import get_db
from app.errors import RateLimitError
from app.models import Account
from app.ratelimit import SlidingWindowLimiter
from app.schemas import AccountOut, LoginIn, RegisterIn, SessionOut

router = APIRouter(prefix="/auth", tags=["auth"])


def enforce_auth_rate_limit(request: Request) -> None:
    limiter: SlidingWindowLimiter = request.app.state.auth_limiter
    host = request.client.host if request.client else "local"
    allowed, retry_after = limiter.hit(
        f"auth:{host}",
        settings.auth_rate_limit,
        settings.auth_rate_window_seconds,
    )
    if not allowed:
        raise RateLimitError(retry_after)


@router.post("/register", response_model=SessionOut)
def register(
    payload: RegisterIn,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    _: None = Depends(enforce_auth_rate_limit),
) -> SessionOut:
    result = register_customer(db, payload, clock)
    db.commit()
    return result


@router.post("/login", response_model=SessionOut)
def login(
    payload: LoginIn,
    db: Session = Depends(get_db),
    clock: Clock = Depends(get_clock),
    _: None = Depends(enforce_auth_rate_limit),
) -> SessionOut:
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
