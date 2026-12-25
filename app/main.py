"""The app: puts all the parts together."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.web import auth, chat, console, eval_hooks, system
from app.worker import jobs


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """On a normal server the app runs its own timer. On Vercel, a website calls the timer."""
    scheduler = None
    if get_settings().scheduler_enabled:
        scheduler = BackgroundScheduler()
        scheduler.add_job(jobs.tick, "interval", minutes=2, max_instances=1, coalesce=True)
        scheduler.start()
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


# httpx logs whole addresses, and ours can contain a pincode.
logging.getLogger("httpx").setLevel(logging.WARNING)

# No public page listing every address of the app.
app = FastAPI(
    title="Delivery Rescue Desk",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "web/static"), name="static")
for part in (auth, chat, console, eval_hooks, system):
    app.include_router(part.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
