"""Packs on this hub, for grown-ups: see what is active, import from an upload or a
USB stick, and roll back. See services/packs.py and docs/PACKS.md."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field

from dependencies import require_hub_runner
from services import packs
from services.pack_format import PackError
from version import VERSION

router = APIRouter(prefix="/api/packs", tags=["packs"], dependencies=[Depends(require_hub_runner)])
MAX_UPLOAD = 500 * 1024 * 1024
Kind = Literal["content", "audio", "app"]


class PackOut(BaseModel):
    id: str
    version: str
    languages: list[str]
    imported_at: str


class KindOut(BaseModel):
    kind: Kind
    active: PackOut | None = Field(description="None: the content that came with the app")
    previous: PackOut | None = Field(description="What rolling back goes to")


class PacksOut(BaseModel):
    app_version: str
    kinds: list[KindOut]


class ImportedOut(BaseModel):
    kind: Kind
    pack: PackOut


class UsbIn(BaseModel):
    path: str = Field(description="One of the paths from GET /api/packs/usb")


def _out(p: packs.Installed | None) -> PackOut | None:
    return PackOut(**p.__dict__) if p else None


@router.get("", response_model=PacksOut)
def list_packs() -> PacksOut:
    """Each kind's active pack and the one before it."""
    return PacksOut(
        app_version=VERSION,
        kinds=[
            KindOut(kind=kind, active=_out(slots["active"]), previous=_out(slots["previous"]))
            for kind, slots in packs.state().items()
        ],
    )


@router.post(
    "",
    response_model=ImportedOut,
    status_code=201,
    responses={413: {"description": "Too big"}, 422: {"description": "Not a pack we accept"}},
)
def upload_pack(file: UploadFile) -> ImportedOut:
    """Import an uploaded .arcxpack: verify it, unpack it and make it active."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "upload.arcxpack"
        with open(path, "wb") as out:
            copied = 0
            while chunk := file.file.read(1024 * 1024):
                copied += len(chunk)
                if copied > MAX_UPLOAD:
                    raise HTTPException(413, "That file is too big to be a pack.")
                out.write(chunk)
        return _import(path)


@router.get("/usb", response_model=list[str])
def usb_packs() -> list[str]:
    """Packs on plugged-in USB sticks."""
    return [str(p) for p in packs.found_on_usb()]


@router.post(
    "/usb",
    response_model=ImportedOut,
    status_code=201,
    responses={404: {"description": "Not on a USB stick"}, 422: {"description": "Not a pack"}},
)
def import_usb_pack(body: UsbIn) -> ImportedOut:
    """Import a pack from a USB stick. Only paths GET /api/packs/usb found."""
    path = Path(body.path)
    if path not in packs.found_on_usb():
        raise HTTPException(404, "That pack isn't on a USB stick. Plug it in and look again.")
    return _import(path)


@router.post(
    "/{kind}/rollback",
    response_model=KindOut,
    responses={409: {"description": "Nothing to roll back"}},
)
def rollback(kind: Kind) -> KindOut:
    """Go back to the previous pack (or to the app's own content)."""
    try:
        packs.rollback(kind)
    except PackError as e:
        raise HTTPException(409, str(e)) from None
    slots = packs.state()[kind]
    return KindOut(kind=kind, active=_out(slots["active"]), previous=_out(slots["previous"]))


def _import(path: Path) -> ImportedOut:
    try:
        kind, installed = packs.import_pack(path)
    except PackError as e:
        raise HTTPException(422, str(e)) from None
    return ImportedOut(kind=kind, pack=_out(installed))
