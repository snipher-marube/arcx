"""Recordings (frontend/src/lib/audio.js): from the active audio pack, else the app's own.

A pack's `<language>/manifest.json` replaces the app's for that language; a file it
names that the pack doesn't hold comes from the app. Served before the built app
(frontend.py), so this only applies to a built app, not to Vite in development.
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from fastapi.responses import FileResponse

from config import settings
from services import packs

router = APIRouter(include_in_schema=False)

# One plain folder and file name each: no "..", no hidden files.
Language = Annotated[str, Path(pattern=r"^[a-z]{2,3}(-[A-Za-z0-9]+)?$")]
Name = Annotated[str, Path(pattern=r"^\w[\w.-]*$")]


@router.get("/audio/{language}/{name}")
def recording(language: Language, name: Name) -> FileResponse:
    for folder in (
        packs.content_dir(language, "audio"),
        settings.FRONTEND_DIST / "audio" / language,
    ):
        if folder and (folder / name).is_file():
            return FileResponse(folder / name)
    raise HTTPException(404)
