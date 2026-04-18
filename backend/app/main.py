from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import database_manager
from app.core.logging import configure_logging
from app.core.queue import queue_publisher
from app.core.telemetry import configure_telemetry
from app.services.bootstrap import bootstrap_defaults

settings = get_settings()
configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    if settings.auto_create_schema:
        await database_manager.create_all()
    async with database_manager.session_factory() as session:
        await bootstrap_defaults(session)
    try:
        yield
    finally:
        await queue_publisher.close()
        await database_manager.dispose()


app = FastAPI(
    title=settings.app_name,
    default_response_class=ORJSONResponse,
    lifespan=lifespan,
)
configure_telemetry(app=app, service_name=settings.otel_service_name)
Instrumentator().instrument(app).expose(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    logger.info(
        "request completed",
        extra={
            "route": f"{request.method} {request.url.path}",
            "status_code": response.status_code,
        },
    )
    response.headers["X-Process-Time"] = f"{time.perf_counter() - started:.4f}"
    return response


app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
