"""Tells teachers and parents when a newer ARCx is out, and updates it on Windows.

See services/updates.py (the check) and services/update_installer.py ("Update now").
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from config import settings
from dependencies import require_hub_runner
from services import update_installer, updates
from version import VERSION

router = APIRouter(prefix="/api/update", tags=["update"])

_installer: update_installer.Installer | None = None


def get_installer() -> update_installer.Installer:
    """The one installer. Downloads go next to the learner database, in the data folder."""
    global _installer
    if _installer is None:
        _installer = update_installer.Installer(settings.DATABASE_PATH.parent)
    return _installer


class UpdateOut(BaseModel):
    version: str
    page_url: str
    download_url: str


class InstallOut(BaseModel):
    state: str  # idle | downloading | installing | failed
    percent: int | None
    message: str | None


class UpdateStatus(BaseModel):
    current: str
    available: UpdateOut | None  # None: up to date, not checked, or no internet
    can_install: bool  # True: "Update now" works here (the installed app on Windows)
    install: InstallOut


@router.get("", response_model=UpdateStatus)
def update_status() -> UpdateStatus:
    found = updates.latest
    installer = get_installer()
    return UpdateStatus(
        current=VERSION,
        available=UpdateOut(**vars(found)) if found else None,
        can_install=update_installer.can_install(),
        install=InstallOut(
            state=installer.state, percent=installer.percent, message=installer.message
        ),
    )


@router.post(
    "/install", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(require_hub_runner)]
)
def install_update() -> dict[str, str]:
    """Download, check and run the new installer. Watch progress with GET /api/update."""
    if not update_installer.can_install():
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Updating from the app works in the Windows app only."
        )
    found = updates.latest
    if found is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "There is no newer version to install.")
    if not get_installer().begin(found):
        raise HTTPException(status.HTTP_409_CONFLICT, "An update is already running.")
    return {"state": "downloading"}
