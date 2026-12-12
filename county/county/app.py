"""The county service's web side: hubs' "Upload now" posts their export to
/api/imports, and county staff read the dashboards at / (behind COUNTY_DASHBOARD_PASSWORD).
Run: `uv run fastapi run county/app.py`."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from county import dashboard
from county.config import settings
from county.imports import BadExport, import_export
from county.store import Store

MAX_FILE = 20 * 1024 * 1024  # a county's weekly summaries are far smaller

app = FastAPI(title="ARCx county service")
templates = Jinja2Templates(Path(__file__).parent / "templates")
# A count the hub left out (null) counted fewer than 5 learners.
templates.env.filters["or_under_5"] = lambda v: "under 5" if v is None else v
basic = HTTPBasic(realm="ARCx county")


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
    # Anyone can post here, so stop reading past MAX_FILE instead of holding it all.
    if int(request.headers.get("content-length") or 0) > MAX_FILE:
        raise HTTPException(413, "Too big for an ARCx export.")
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_FILE:
            raise HTTPException(413, "Too big for an ARCx export.")
    data = bytes(data)
    try:
        done = import_export(store(), data, settings.KEY_FILE.read_text().strip())
    except BadExport as e:
        raise HTTPException(422, str(e)) from None
    return ImportedOut(summaries=done.summaries, new=done.new)


def staff(creds: Annotated[HTTPBasicCredentials, Depends(basic)]) -> None:
    """The dashboards show every school's numbers: county staff only."""
    if not settings.DASHBOARD_PASSWORD:
        raise HTTPException(503, "Set COUNTY_DASHBOARD_PASSWORD to open the dashboards.")
    if not secrets.compare_digest(creds.password.encode(), settings.DASHBOARD_PASSWORD.encode()):
        raise HTTPException(401, "Wrong password.", {"WWW-Authenticate": "Basic"})


@app.get("/", response_class=HTMLResponse, dependencies=[Depends(staff)])
def overview(request: Request) -> HTMLResponse:
    found = dashboard.schools(store())
    return templates.TemplateResponse(
        request,
        "overview.html",
        {
            "schools": found,
            "alerts": dashboard.alerts(found, settings.LOW_USE_SHARE),
            "share": settings.LOW_USE_SHARE,
        },
    )


@app.get("/schools/{school_id}", response_class=HTMLResponse, dependencies=[Depends(staff)])
def school(request: Request, school_id: int) -> HTMLResponse:
    found = next((s for s in dashboard.schools(store()) if s.id == school_id), None)
    if found is None:
        raise HTTPException(404, "No such school.")
    return templates.TemplateResponse(
        request,
        "school.html",
        {"school": found, "low_use": lambda w: dashboard.low_use(w, settings.LOW_USE_SHARE)},
    )
