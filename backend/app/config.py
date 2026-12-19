from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE_PATH = BACKEND_ROOT / "data" / "caterpro.db"

# Public local demo passwords. Production refuses a demo or blank superadmin
# or admin password when that account is missing or still stored that way,
# unless ALLOW_DEFAULT_PASSWORDS=true. Staff and the demo customer are not
# seeded in production.
DEMO_SUPERADMIN_PASSWORD = "CaterPro-Superadmin"
DEMO_ADMIN_PASSWORD = "CaterPro-Admin"
DEMO_STAFF_PASSWORD = "CaterPro-Staff"
DEMO_CUSTOMER_PASSWORD = "CaterPro-Customer"


class Settings(BaseSettings):
    caterpro_env: str = "development"
    # Relative sqlite URLs are resolved against backend/, so this is
    # backend/data/caterpro.db no matter which directory started the process.
    database_url: str = "sqlite:///./data/caterpro.db"
    shop_timezone: str = "Asia/Kolkata"
    # Empty means local Vite origins outside production, and no extra origins in production.
    cors_origins: str = ""
    allow_default_passwords: bool = False
    auth_admin_phone: str = "9800000001"
    auth_admin_password: str = DEMO_ADMIN_PASSWORD
    auth_staff_phone: str = "9800000002"
    auth_staff_password: str = DEMO_STAFF_PASSWORD
    auth_customer_phone: str = "9800000003"
    auth_customer_password: str = DEMO_CUSTOMER_PASSWORD
    auth_customer_name: str = "Demo Customer"
    auth_superadmin_login: str = "superadmin"
    auth_superadmin_password: str = DEMO_SUPERADMIN_PASSWORD
    auth_superadmin_name: str = "superadmin"
    # Sliding window shared by login and register, per client address.
    auth_rate_limit: int = 30
    auth_rate_window_seconds: int = 60
    # Optional. Empty uses the on-device menu planner. Never send this to the browser.
    xai_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT.parent / ".env"),
        extra="ignore",
    )


settings = Settings()
