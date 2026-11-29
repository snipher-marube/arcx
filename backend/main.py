import asyncio
import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from dependencies import get_db, get_skill_map
from frontend import has_build, serve_frontend
from routers.learners import router as learners_router
from routers.lesson import router as lesson_router
from routers.placement import router as placement_router
from routers.tutor import router as tutor_router
from services import story_writer
from services.story_store import StoryStore


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Write word problems in the background while the app runs.
    task = None
    if settings.STORY_TARGET_PER_SKILL > 0:
        # Respect test overrides, so tests never open the real learner database.
        db = app.dependency_overrides.get(get_db, get_db)()
        store = StoryStore(db)
        task = asyncio.create_task(
            story_writer.run(store, get_skill_map(), settings.STORY_TARGET_PER_SKILL)
        )
    yield
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title="Kenya Math Tutor API",
    description="Offline math tutor for Kenyan Lower Primary, Grades 1-3 (CBE aligned)",
    version="0.1.0",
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

app.include_router(learners_router)
app.include_router(lesson_router)
app.include_router(placement_router)
app.include_router(tutor_router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}


if not has_build(settings.FRONTEND_DIST):
    # No built app yet: say so at `/`. Use Vite for development, or `make start`.
    @app.get("/")
    async def root():
        return {
            "status": "ok",
            "message": "math tutor AI is running. Build the app with `make start` to use it here.",
        }


# Last, so every API route above is matched first.
serve_frontend(app, settings.FRONTEND_DIST)
