"""FastAPI application entrypoint for VoiceOps CI."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import SessionLocal, init_db
from app.routers import health, metrics, runs, scenarios, suites
from app.seed import bootstrap_database


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    init_db()
    db = SessionLocal()
    try:
        bootstrap_database(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description=(
            "Automated test runner, evaluator, and evidence API for AI voice agents "
            "(deterministic mock provider + official ElevenLabs Agents Testing API)."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_prefix = "/api"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(suites.router, prefix=api_prefix)
    app.include_router(scenarios.router, prefix=api_prefix)
    app.include_router(runs.router, prefix=api_prefix)
    app.include_router(metrics.router, prefix=api_prefix)

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
