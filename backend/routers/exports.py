"""Export class summaries for the county, for grown-ups: to a USB stick or uploaded.
Off by default. See services/exports.py and docs/CHILD_SAFETY.md."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from config import settings
from dependencies import SkillMapDep, get_db, require_hub_runner
from services import exports
from services.db import Database

router = APIRouter(
    prefix="/api/exports", tags=["exports"], dependencies=[Depends(require_hub_runner)]
)
DbDep = Annotated[Database, Depends(get_db)]


class ExportsOut(BaseModel):
    off: Literal["off", "no-county-key"] | None = Field(
        description="Why exports can't be made; null when they can"
    )
    waiting: int = Field(description="Summaries not yet exported (0 while off)")
    can_upload: bool = Field(description="A county URL is set")
    hub_key: str | None = Field(
        description="This hub's public key, for the county to register it (null while off)"
    )


class UsbIn(BaseModel):
    path: str = Field(description="One of the folders from GET /api/exports/usb")


class ExportedOut(BaseModel):
    summaries: int = Field(description="Summaries in the file; 0 when there was nothing new")
    file: str | None = Field(default=None, description="Where the file was saved (USB)")


def _make(db: Database, skill_map) -> exports.Export | None:
    if exports.why_off():
        raise HTTPException(409, "Exports are switched off on this hub.")
    return exports.make(db, [s.id for s in skill_map])


@router.get("", response_model=ExportsOut)
def status(skill_map: SkillMapDep, db: DbDep) -> ExportsOut:
    off = exports.why_off()
    return ExportsOut(
        off=off,
        waiting=0 if off else exports.waiting(db, [s.id for s in skill_map]),
        can_upload=settings.COUNTY_URL is not None,
        hub_key=None if off else exports.hub_public_key(),
    )


@router.get("/usb", response_model=list[str])
def usb_folders() -> list[str]:
    """Plugged-in USB sticks to save an export on."""
    return [str(p) for p in exports.usb_folders()]


@router.post("/usb", response_model=ExportedOut, responses={404: {}, 409: {}, 507: {}})
def export_to_usb(body: UsbIn, skill_map: SkillMapDep, db: DbDep) -> ExportedOut:
    folder = next((p for p in exports.usb_folders() if str(p) == body.path), None)
    if folder is None:
        raise HTTPException(404, "That USB stick isn't plugged in.")
    export = _make(db, skill_map)
    if export is None:
        return ExportedOut(summaries=0)
    try:
        path = exports.to_usb(export, folder)
    except OSError as e:  # full, read-only or pulled out: nothing is marked
        raise HTTPException(507, f"Couldn't save on the USB stick: {e.strerror or e}") from None
    exports.mark(db, export)
    return ExportedOut(summaries=len(export.rows), file=str(path))


@router.post("/upload", response_model=ExportedOut, responses={409: {}, 502: {}})
def upload_now(skill_map: SkillMapDep, db: DbDep) -> ExportedOut:
    if settings.COUNTY_URL is None:
        raise HTTPException(409, "No county address is set on this hub.")
    export = _make(db, skill_map)
    if export is None:
        return ExportedOut(summaries=0)
    try:
        exports.upload(export, settings.COUNTY_URL)
    except exports.ExportError as e:
        raise HTTPException(502, str(e)) from None
    exports.mark(db, export)
    return ExportedOut(summaries=len(export.rows))
