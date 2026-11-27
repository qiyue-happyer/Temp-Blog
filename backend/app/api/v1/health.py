"""Health check - never leaks configuration details."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter
from sqlalchemy import text

from app.core.deps import DbSession
from app.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut, summary="健康检查")
async def health(db: DbSession) -> HealthOut:
    database = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover - degraded path
        database = "error"
    return HealthOut(status="ok", time=datetime.now(), database=database)
