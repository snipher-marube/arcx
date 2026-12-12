import asyncio
import contextlib
import logging
import re
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from config import settings
from dependencies import get_db, get_skill_map
from frontend import has_build, serve_frontend
from routers.assessments import router as assessments_router
from routers.audio import router as audio_router
from routers.classes import router as classes_router
from routers.exports import router as exports_router
from routers.hub import router as hub_router
from routers.learners import router as learners_router
from routers.lesson import router as lesson_router
from routers.overview import router as overview_router
from routers.packs import router as packs_router
from routers.placement import router as placement_router
from routers.tutor import router as tutor_router
from routers.updates import router as updates_router
from routers.usage import router as usage_router
from services import background_writer, hub_network, hub_pin, retention
from services.feedback_store import FeedbackStore
from services.story_store import StoryStore
from version import VERSION

logger = logging.getLogger(__name__)
RETENTION_EVERY = 6 * 3600  # seconds

# `make start` and `fastapi run` bind ARCX_HOST too: never on the network without a PIN.
if refusal := hub_pin.lan_refusal(
    settings.ARCX_HOST,
    settings.ARCX_ADMIN_PIN is not None or hub_network.pin_chosen(settings.DATABASE_PATH),
):
    raise SystemExit(refusal)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Write word problems and feedback lines in the background while the app runs.
    task = None
    story_target = settings.STORY_TARGET_PER_SKILL
    feedback_target = settings.FEEDBACK_TARGET_PER_SITUATION
    if story_target > 0 or feedback_target > 0:
        # Respect test overrides, so tests never open the real learner database.
        db = app.dependency_overrides.get(get_db, get_db)()
        task = asyncio.create_task(
            background_writer.run(
                StoryStore(db), FeedbackStore(db), get_skill_map(), story_target, feedback_target
            )
        )
    keeper = asyncio.create_task(_retention(app.dependency_overrides.get(get_db, get_db)()))
    yield
    for running in (task, keeper):
        if running is not None:
            running.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await running


async def _retention(db) -> None:
    """End-of-year deletion, at start and every few hours: a hub may run past 1 January."""
    skill_ids = [s.id for s in get_skill_map()]
    while True:
        try:
            await asyncio.to_thread(retention.run, db, skill_ids, settings.TIMEZONE)
        except Exception:
            logger.exception("Retention failed; trying again later")
        await asyncio.sleep(RETENTION_EVERY)


app = FastAPI(
    title="ARCx API",
    description="ARCx: offline maths tutor for Kenyan Lower Primary, Grades 1-3 (CBE aligned)",
    version=VERSION,
    lifespan=lifespan,
)

# Allow the Vite frontend to call this API. Origins come from settings.CORS_ORIGINS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_headers=["*"],
    allow_methods=["*"],
)

# Hosts that are the hub itself: its names, and any address typed as numbers.
_OWN_HOST = re.compile(r"^(arcx(\.local)?|localhost|[\d.]+|\[[\da-f:.]+\])(:\d+)?$", re.I)


@app.middleware("http")
async def captive_portal(request: Request, call_next):
    """On the hub's own Wi-Fi, send requests for other sites to the tutor (PR-30b)."""
    host = request.headers.get("host", "")
    if settings.ARCX_CAPTIVE_URL and host and not _OWN_HOST.match(host):
        return RedirectResponse(settings.ARCX_CAPTIVE_URL, status_code=302)
    return await call_next(request)


app.include_router(hub_router)
app.include_router(classes_router)
app.include_router(learners_router)
app.include_router(overview_router)
app.include_router(lesson_router)
app.include_router(placement_router)
app.include_router(assessments_router)
app.include_router(tutor_router)
app.include_router(updates_router)
app.include_router(usage_router)
app.include_router(packs_router)
app.include_router(exports_router)
app.include_router(audio_router)


@app.get("/health")
async def health_check():
    # `app` lets the desktop launcher tell this tutor apart from other programs on the port.
    return {"status": "ok", "app": "arcx"}


if not has_build(settings.FRONTEND_DIST):
    # No built app yet: say so at `/`. Use Vite for development, or `make start`.
    @app.get("/")
    async def root():
        return {
            "status": "ok",
            "message": "ARCx is running. Build the app with `make start` to use it here.",
        }


# Last, so every API route above is matched first.
serve_frontend(app, settings.FRONTEND_DIST)
