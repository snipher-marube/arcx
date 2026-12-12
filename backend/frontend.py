"""Serve the built web app from FastAPI, so the whole tutor runs as one process.

After `npm run build` (or `make start`), the app is in `frontend/dist`. When that
folder has an `index.html`, the app is served at `/`, next to the API at `/api`.
Without a build, nothing changes: run Vite for development as usual.

A newer web app from an app pack (services/packs.py) is served in its place, from the
next request on: devices pick it up when they next load the page.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from services import packs


def has_build(dist: Path) -> bool:
    return (dist / "index.html").is_file()


def serve_frontend(app: FastAPI, dist: Path) -> bool:
    """Serve the built app at `/`. Returns False (and does nothing) without a build.

    Call this after adding every API route: the app is mounted last, so `/api`,
    `/docs` and `/health` are matched first.
    """
    if not has_build(dist):
        return False
    app.mount("/", _Frontend(dist), name="frontend")
    return True


class _Frontend:
    """The active app pack's web app, else the bundled one, chosen per request."""

    def __init__(self, bundled: Path):
        self.bundled = bundled

    async def __call__(self, scope, receive, send) -> None:
        await _files(packs.frontend_dir() or self.bundled)(scope, receive, send)


@lru_cache(maxsize=4)
def _files(folder: Path) -> StaticFiles:
    return StaticFiles(directory=folder, html=True)
