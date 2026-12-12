from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings. Override any value with an environment variable or a `.env` file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:1.5b"
    # Max seconds to wait for a full model reply before giving up (returns 504).
    OLLAMA_TIMEOUT: float = Field(default=120.0, gt=0)
    # Max length of a model reply, in tokens (about 3/4 of a word each). Keeps
    # answers short for young children and stops rambling past OLLAMA_TIMEOUT.
    OLLAMA_MAX_REPLY_TOKENS: int = Field(default=200, gt=0)
    # How many model layers Ollama puts on the GPU. Unset lets Ollama decide. Set 0
    # to use only the CPU, which is much faster on laptops with a small GPU.
    OLLAMA_NUM_GPU: int | None = Field(default=None, ge=0)
    # Word problems the AI writes ahead of time, per skill, while the app runs.
    # 0 turns the background writer off. See services/background_writer.py.
    STORY_TARGET_PER_SKILL: int = Field(default=20, ge=0)
    # Feedback lines the AI writes ahead of time for each situation (right first
    # time, right after trying, not yet). 0 turns this off. See services/feedback_lines.py.
    FEEDBACK_TARGET_PER_SITUATION: int = Field(default=30, ge=0)
    # How often a lesson problem is a saved word problem instead of a plain sum,
    # when the skill has stories (0 = never, 1 = always).
    STORY_SHARE: float = Field(default=0.3, ge=0, le=1)
    # Default grade when a request doesn't send one (Lower Primary: 1-3).
    GRADE_LEVEL: int = Field(default=2, ge=1, le=3)
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]
    # Local SQLite file for learners and progress. Never leaves the device.
    DATABASE_PATH: Path = Path(__file__).resolve().parent / "data" / "arcx.db"
    # The built web app (`npm run build`). When it exists, FastAPI serves it at `/`,
    # so the whole tutor runs as one process. See `make start`.
    FRONTEND_DIST: Path = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    # The installed app asks GitHub once at start whether a newer version is out, and
    # tells teachers and parents. No learner data is sent. False turns it off.
    # See services/updates.py.
    ARCX_UPDATE_CHECK: bool = True
    # Export class summaries for the county (PR-25), to a USB stick or COUNTY_URL. Off
    # until the DPIA, ODPC registration and county agreement are in place; it also needs
    # the county's key in backend/exports/county_key.txt. See docs/CHILD_SAFETY.md.
    ARCX_EXPORT: bool = False
    # End-of-year deletion (services/retention.py): on 1 January, delete the learners of
    # classes whose school year has ended, and everything about them. On by default.
    ARCX_RETENTION: bool = True
    # Knowledge estimate (services/knowledge.py): put a known skill aside for the day when
    # it can't be mastered until tomorrow, and review shaky skills sooner. Off by default.
    ARCX_KNOWLEDGE: bool = False
    # Where "Upload now" sends exports (POST). None: USB only. Use HTTPS; the file is
    # encrypted and signed either way.
    COUNTY_URL: str | None = None
    # Time zone for counting "different days" in the mastery rule.
    TIMEZONE: str = "Africa/Nairobi"
    # Grown-ups PIN (4-8 digits). When set, class progress, deleting learners,
    # re-running placement and installing updates ask for it first. Unset = no PIN.
    # Needed before other devices may connect (hub mode). See services/hub_pin.py.
    ARCX_ADMIN_PIN: str | None = Field(default=None, pattern=r"^\d{4,8}$")
    # Teachers' PIN (4-8 digits, needs ARCX_ADMIN_PIN). When set, it opens the teaching
    # screens only, and ARCX_ADMIN_PIN opens only running the hub (packs, hub health,
    # county export, school usage, updates). Unset = ARCX_ADMIN_PIN opens everything.
    ARCX_TEACHER_PIN: str | None = Field(default=None, pattern=r"^\d{4,8}$")
    # Where the app listens. 127.0.0.1 = this computer only. 0.0.0.0 = hub mode:
    # tablets and phones on the same network can connect (needs ARCX_ADMIN_PIN).
    # shortcut: no single-interface addresses yet; add one if a hub needs it.
    ARCX_HOST: Literal["127.0.0.1", "0.0.0.0"] = "127.0.0.1"
    # The port the desktop app listens on (`make start` uses 8000). If it's taken by
    # another program, the desktop app picks a free one.
    ARCX_PORT: int = Field(default=8765, ge=1, le=65535)
    # Serve HTTPS with a certificate this computer makes (needs `openssl`), so phones
    # can install the app from the hub. Phones trust the hub once: see docs/SETUP.md.
    # Only the desktop app and hub (launcher.py); `make start` stays on HTTP.
    ARCX_HTTPS: bool = False
    # The hub image's own Wi-Fi (PR-30b): every name resolves to the hub there, so a
    # request for any other site (a phone checking for internet) is sent here instead,
    # and the phone shows ARCx as the network's sign-in page. Empty: off.
    ARCX_CAPTIVE_URL: str = ""

    @model_validator(mode="after")
    def _hubs_write_nothing(self) -> "Settings":
        # Hubs get stories and feedback lines from content packs (tools/studio.py), so
        # they start cleanly without Ollama. Setting a target still turns writing on.
        if self.ARCX_HOST == "0.0.0.0":
            for name in ("STORY_TARGET_PER_SKILL", "FEEDBACK_TARGET_PER_SITUATION"):
                if name not in self.model_fields_set:
                    setattr(self, name, 0)
        return self

    @model_validator(mode="after")
    def _teacher_pin_needs_a_hub_pin(self) -> "Settings":
        if self.ARCX_TEACHER_PIN is not None and self.ARCX_ADMIN_PIN is None:
            raise ValueError("ARCX_TEACHER_PIN needs ARCX_ADMIN_PIN (the hub's PIN) set too")
        if self.ARCX_TEACHER_PIN is not None and self.ARCX_TEACHER_PIN == self.ARCX_ADMIN_PIN:
            raise ValueError("ARCX_TEACHER_PIN must differ from ARCX_ADMIN_PIN")
        return self

    @field_validator("TIMEZONE")
    @classmethod
    def _known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"Unknown time zone: {value!r} (example: Africa/Nairobi)") from None
        return value


settings = Settings()
