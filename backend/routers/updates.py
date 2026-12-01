"""Tells teachers and parents when a newer Math Tutor is out. See services/updates.py."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from services import updates
from version import VERSION

router = APIRouter(prefix="/api/update", tags=["update"])


class UpdateOut(BaseModel):
    version: str
    page_url: str
    download_url: str


class UpdateStatus(BaseModel):
    current: str
    available: UpdateOut | None  # None: up to date, not checked, or no internet


@router.get("", response_model=UpdateStatus)
def update_status() -> UpdateStatus:
    found = updates.latest
    return UpdateStatus(
        current=VERSION,
        available=UpdateOut(**vars(found)) if found else None,
    )
