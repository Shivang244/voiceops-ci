"""Health check router."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.providers.mock_provider import MOCK_PROFILES
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    db.execute(text("SELECT 1"))
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        database="sqlite:connected",
        elevenlabs_configured=settings.elevenlabs_configured,
        elevenlabs_agent_id_set=bool(settings.elevenlabs_agent_id),
        available_mock_profiles=list(MOCK_PROFILES.values()),
    )
