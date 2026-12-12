"""The county service's web side. 26a: hubs' "Upload now" posts their export here.
Dashboards come in PR-26b. Run: `uv run fastapi run county/app.py`."""

from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from county.config import settings
from county.imports import BadExport, import_export
from county.store import Store

MAX_FILE = 20 * 1024 * 1024  # a county's weekly summaries are far smaller

app = FastAPI(title="ARCx county service")


@lru_cache
def store() -> Store:
    return Store(settings.DATABASE)


class ImportedOut(BaseModel):
    summaries: int
    new: bool


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "app": "arcx-county"}


@app.post("/api/imports", response_model=ImportedOut, responses={413: {}, 422: {}})
async def receive(request: Request) -> ImportedOut:
    """A hub's export, as the request body. The hub's signature is its credential: only
    files from registered hubs, for this county's key, are kept."""
    data = await request.body()
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Too big for an ARCx export.")
    try:
        done = import_export(store(), data, settings.KEY_FILE.read_text().strip())
    except BadExport as e:
        raise HTTPException(422, str(e)) from None
    return ImportedOut(summaries=done.summaries, new=done.new)
