import asyncio
import logging
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

import requests
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import text

from . import containers, ide_origin, limits, llm_gateway, metrics, observability, preview, shared
from .config import get_settings
from .db import init_db
from .content import init_content
from .labs import init_labs
from .reaper import reaper_loop
from .routers import (
    billing_routes,
    custom_lab_routes,
    hackathon_routes,
    admin_routes,
    ai_routes,
    auth_routes,
    certificate_routes,
    jarvis_live_routes,
    jarvis_routes,
    check_routes,
    engagement_routes,
    file_routes,
    lab_routes,
    library_routes,
    contact_routes,
    oauth_routes,
    preview_routes,
    progress_routes,
    slot_routes,
    terminal_routes,
    quiz_routes,
)

observability.setup_logging()  # LOG_FORMAT=json for one JSON object a line
observability.setup_sentry()  # only with SENTRY_DSN; otherwise nothing is sent anywhere
log = logging.getLogger("labbox")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    init_labs(settings.LABS_DIR)  # raises (and stops startup) if any lab is invalid
    init_content(settings.LABS_DIR.parent)  # skill maps, drills, onboarding next to labs/; same rule
    init_db()
    from . import custom_labs

    custom_labs.recover()  # custom-lab builds cut short by a restart are marked failed (after the migrations)
    settings.VOLUMES_DIR.mkdir(parents=True, exist_ok=True)
    settings.CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    # Opening a lab waits for Docker in a thread. Python's own pool has six on a server with two processors: too few when a
    # class opens its labs together. Checks have a pool of their own (checker.py), so a long one never keeps a lab waiting.
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(settings.BLOCKING_THREADS, thread_name_prefix="blocking"))
    reaper = asyncio.create_task(reaper_loop())
    gateway = asyncio.create_task(llm_gateway.serve()) if settings.LLM_GATEWAY_ENABLED else None
    yield
    reaper.cancel()
    if gateway:
        gateway.cancel()
    await preview.close_client()


app = FastAPI(title="LabBox by Telusko", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(ide_origin.HostSplit)  # VS Code and Preview on their own address, when IDE_ORIGIN is set
app.add_middleware(observability.RequestMiddleware)  # request ids, metrics, slow and failed requests
app.include_router(auth_routes.router)
app.include_router(quiz_routes.router)
app.include_router(lab_routes.router)
app.include_router(lab_routes.public_router)
app.include_router(file_routes.router)
app.include_router(check_routes.router)
app.include_router(terminal_routes.router)
app.include_router(progress_routes.router)
app.include_router(engagement_routes.router)
app.include_router(preview_routes.router)
app.include_router(ai_routes.router)
app.include_router(admin_routes.router)
app.include_router(slot_routes.router)
app.include_router(certificate_routes.router)
app.include_router(oauth_routes.router)
app.include_router(library_routes.router)
app.include_router(library_routes.admin_router)
app.include_router(contact_routes.router)
app.include_router(contact_routes.admin_router)
app.include_router(jarvis_routes.router)
app.include_router(jarvis_live_routes.router)
app.include_router(jarvis_routes.admin_router)
app.include_router(billing_routes.router)
app.include_router(custom_lab_routes.router)
app.include_router(hackathon_routes.router)


@app.exception_handler(requests.exceptions.Timeout)
@app.exception_handler(requests.exceptions.ConnectionError)
async def docker_too_slow(request: Request, error: Exception) -> JSONResponse:
    """Docker's own library is the only one here that uses `requests`, and it gives up after a minute without an answer: a
    server with far too much to do. The learner reads what to do now, not "Internal Server Error"."""
    log.error("Docker did not answer in time: %s %s: %s", request.method, request.url.path, error)
    return JSONResponse({"detail": limits.BUSY_MESSAGE}, status_code=503)


class Health(BaseModel):
    ok: bool
    docker: bool
    database: bool = True
    shared_state: bool = True  # Redis (or memory, which is always fine)
    release: str = ""  # the commit being served (set by the release script); empty in development


def _database_ok() -> bool:
    try:
        from .db import engine

        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@app.get("/api/health", response_model=Health)
async def health() -> Health:
    docker, database, state = await asyncio.gather(
        asyncio.to_thread(containers.docker_ok), asyncio.to_thread(_database_ok), asyncio.to_thread(shared.ping)
    )
    # ok keeps its old meaning (the backend answers); each part reports on its own.
    return Health(ok=True, docker=docker, database=database, shared_state=state, release=get_settings().RELEASE)


@app.get("/metrics", include_in_schema=False, response_class=PlainTextResponse)
async def prometheus_metrics(request: Request) -> PlainTextResponse:
    """Prometheus' text format. Only for this machine or a request with METRICS_TOKEN (Phase H6)."""
    if not metrics.allowed(request.client.host if request.client else None, request.headers.get("authorization")):
        raise HTTPException(404)
    body = await asyncio.to_thread(metrics.render)
    return PlainTextResponse(body, media_type="text/plain; version=0.0.4")
