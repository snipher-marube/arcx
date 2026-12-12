from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Override with environment variables (COUNTY_...) or a `.env` file."""

    model_config = SettingsConfigDict(env_prefix="COUNTY_", env_file=".env", extra="ignore")

    # The county's database: one SQLite file.
    DATABASE: Path = Path(__file__).resolve().parent.parent / "data" / "county.db"
    # The county's private key (from `python -m tools.export keygen` in backend/). Only
    # this machine can open hub exports. Never commit or copy it elsewhere.
    KEY_FILE: Path = Path(__file__).resolve().parent.parent / "data" / "county.key"


settings = Settings()
