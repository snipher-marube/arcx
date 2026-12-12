from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Override with environment variables (COUNTY_...) or a `.env` file."""

    model_config = SettingsConfigDict(env_prefix="COUNTY_", env_file=".env", extra="ignore")

    # The county's database: one SQLite file.
    DATABASE: Path = Path(__file__).resolve().parent.parent / "data" / "county.db"
    # The county's private key (from `python -m tools.export keygen` in backend/). Only
    # this machine can open hub exports. Never commit or copy it elsewhere.
    KEY_FILE: Path = Path(__file__).resolve().parent.parent / "data" / "county.key"
    # The dashboards' password (any user name). Empty: the dashboards stay closed.
    # At least 16 characters: the service is on the internet and doesn't slow guessing.
    DASHBOARD_PASSWORD: str = ""
    # A class is "low use" in a week when fewer than this share of its learners practised.
    LOW_USE_SHARE: float = 0.5

    @field_validator("DASHBOARD_PASSWORD")
    @classmethod
    def _long_enough(cls, value: str) -> str:
        if value and len(value) < 16:
            raise ValueError("needs at least 16 characters (anyone on the internet can guess)")
        return value


settings = Settings()
