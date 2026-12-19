"""Create or update the local admin account.

Username: admin
Password: qwerty12345
Role: admin

The password is stored only as a bcrypt hash.
"""

import bcrypt
from sqlalchemy import select

from app.clock import Clock
from app.config import settings
from app.database import make_engine, make_session_factory, run_migrations
from app.models import Account

USERNAME = "admin"
PASSWORD = "qwerty12345"
ROLE = "admin"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def main() -> None:
    run_migrations(settings.database_url)
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    clock = Clock(settings.shop_timezone)
    password_hash = hash_password(PASSWORD)
    with session_factory() as db:
        account = db.scalar(select(Account).where(Account.phone == USERNAME))
        if account is None:
            db.add(
                Account(
                    name=USERNAME,
                    phone=USERNAME,
                    role=ROLE,
                    password_hash=password_hash,
                    created_at=clock.now(),
                )
            )
            action = "Created"
        else:
            account.name = USERNAME
            account.role = ROLE
            account.password_hash = password_hash
            action = "Updated"
        db.commit()
    print(f"{action} user {USERNAME} with role {ROLE}.")


if __name__ == "__main__":
    main()
