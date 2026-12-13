"""Settings that change between a laptop and a public host."""

import logging
import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import (
    DEMO_ADMIN_PASSWORD,
    DEMO_CUSTOMER_PASSWORD,
    DEMO_STAFF_PASSWORD,
    DEMO_SUPERADMIN_PASSWORD,
    settings,
)
from app.errors import BookingError

log = logging.getLogger("caterpro.hosting")

# Local demo passwords. They are not secrets. Production refuses a demo or
# blank superadmin or admin password when that account is missing, or when the
# stored password is still a demo value, unless ALLOW_DEFAULT_PASSWORDS is true.
# Staff and the demo customer are not seeded in production.
DEFAULT_PASSWORDS = {
    "superadmin": DEMO_SUPERADMIN_PASSWORD,
    "admin": DEMO_ADMIN_PASSWORD,
    "staff": DEMO_STAFF_PASSWORD,
    "customer": DEMO_CUSTOMER_PASSWORD,
}

PASSWORD_ENV = {
    "superadmin": "AUTH_SUPERADMIN_PASSWORD",
    "admin": "AUTH_ADMIN_PASSWORD",
    "staff": "AUTH_STAFF_PASSWORD",
    "customer": "AUTH_CUSTOMER_PASSWORD",
}

LOCAL_DEV_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


class ProductionConfigError(RuntimeError):
    """The public process must not keep serving with local demo configuration."""


def is_production() -> bool:
    raw = os.environ.get("CATERPRO_ENV")
    if raw is None:
        raw = settings.caterpro_env
    return raw.strip().lower() == "production"


def allow_default_passwords() -> bool:
    """True only for an explicit opt-in. Unset, empty, and false keep the refusal."""
    if "ALLOW_DEFAULT_PASSWORDS" in os.environ:
        return os.environ.get("ALLOW_DEFAULT_PASSWORDS", "").strip().lower() in {"1", "true", "yes"}
    return settings.allow_default_passwords


def _gate_demo_passwords(detail: str) -> None:
    if allow_default_passwords():
        text = (
            "WARNING: ALLOW_DEFAULT_PASSWORDS=true, so this production process is starting anyway. "
            f"CATERPRO_ENV=production and {detail} "
            "Anyone who knows these demo passwords can sign in on the public site. "
            "Change the superadmin and admin passwords, then set ALLOW_DEFAULT_PASSWORDS to false or remove it, and redeploy."
        )
        log.warning(text)
        print(text, file=sys.stderr, flush=True)
        return
    raise ProductionConfigError(f"Refusing to start because CATERPRO_ENV=production and {detail}")


def split_csv(value: str) -> list[str]:
    return [part.strip().rstrip("/") for part in value.split(",") if part.strip()]


def cors_allow_origins() -> list[str]:
    configured = split_csv(settings.cors_origins)
    if configured:
        return configured
    if is_production():
        return []
    return list(LOCAL_DEV_ORIGINS)


def _configured_password(role: str) -> str:
    return {
        "superadmin": settings.auth_superadmin_password,
        "admin": settings.auth_admin_password,
        "staff": settings.auth_staff_password,
        "customer": settings.auth_customer_password,
    }[role]


def uses_demo_password(password: str) -> bool:
    text = password.strip()
    return not text or text in set(DEFAULT_PASSWORDS.values())


# Production creates only these when the account is missing. Staff and the
# demo customer are local accounts and are not seeded on the public site.
_PRODUCTION_SEEDED_ROLES = ("superadmin", "admin")


def _account_phone(role: str) -> str:
    if role == "superadmin":
        return settings.auth_superadmin_login.strip().lower()
    from app.errors import normalize_phone

    raw = {
        "admin": settings.auth_admin_phone,
        "staff": settings.auth_staff_phone,
        "customer": settings.auth_customer_phone,
    }[role]
    try:
        return normalize_phone(raw)
    except BookingError as error:
        env = {"admin": "AUTH_ADMIN_PHONE", "staff": "AUTH_STAFF_PHONE", "customer": "AUTH_CUSTOMER_PHONE"}[role]
        raise ProductionConfigError(f"{env} must be a 10-digit mobile number.") from error


def configured_demo_roles(session: Session | None = None) -> list[str]:
    """Roles whose configured password is still a demo or blank value.

    Outside production every such role is returned. In production, staff and
    the demo customer are omitted. Superadmin and admin count only when that
    account is missing, because startup would then create it with the configured
    password. An account that already exists is left to the stored-password check.
    """
    roles = [role for role in DEFAULT_PASSWORDS if uses_demo_password(_configured_password(role))]
    if not is_production():
        return roles
    roles = [role for role in roles if role in _PRODUCTION_SEEDED_ROLES]
    if session is None:
        return roles
    from app.models import Account

    missing: list[str] = []
    for role in roles:
        phone = _account_phone(role)
        account = session.scalar(select(Account).where(Account.phone == phone))
        if account is None:
            missing.append(role)
    return missing


def assert_configured_passwords(session: Session | None = None) -> None:
    if not is_production():
        return
    roles = configured_demo_roles(session)
    if not roles:
        return
    names = ", ".join(PASSWORD_ENV[role] for role in roles)
    _gate_demo_passwords(
        "these passwords are still local demo values and that account is missing, "
        f"so startup would create it with them: {names}. "
        "Set each one to its own password. Empty is refused. "
        "CaterPro-Superadmin and CaterPro-Admin are refused. "
        "Staff and the demo customer are not created in production. "
        "A superadmin or admin account that already exists keeps the password in the database, "
        "and the environment value is not a problem for it."
    )


def database_demo_roles(session: Session) -> list[str]:
    """Shop accounts whose stored password is still one of the demo values."""
    from app.auth import verify_password
    from app.models import Account

    checked = list(DEFAULT_PASSWORDS)
    if is_production():
        checked = [role for role in checked if role in _PRODUCTION_SEEDED_ROLES]
    demos = list(DEFAULT_PASSWORDS.values())
    found: list[str] = []
    for role in checked:
        phone = _account_phone(role)
        account = session.scalar(select(Account).where(Account.phone == phone))
        if account is None:
            continue
        if any(verify_password(demo, account.password_hash) for demo in demos):
            found.append(role)
    return found


def assert_stored_passwords(session: Session) -> None:
    if not is_production():
        return
    roles = database_demo_roles(session)
    if not roles:
        return
    names = ", ".join(roles)
    _gate_demo_passwords(
        "these accounts in the database still accept a "
        f"local demo password: {names}. "
        "AUTH_SUPERADMIN_PASSWORD and AUTH_ADMIN_PASSWORD are used only when that account is missing. "
        "They do not replace a password already stored. "
        "Sign in and change the superadmin and admin passwords. "
        "A later deploy does not overwrite /data/caterpro.db."
    )
