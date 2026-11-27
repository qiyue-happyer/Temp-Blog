"""Async engine / session factory."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=settings.db_echo,
    # asyncmy's ping() cannot run outside a greenlet, so pool_pre_ping breaks on
    # the second checkout; pool_recycle keeps connections shorter than
    # MySQL's wait_timeout instead.
    pool_pre_ping=False,
    pool_recycle=1800,
    pool_size=10,
    max_overflow=20,
)

# Anything slower than this is written to data/logs/slow.log (plan M5-3).
SLOW_QUERY_MS = 250
_slow_logger = logging.getLogger("app.slowquery")


@event.listens_for(engine.sync_engine, "before_cursor_execute")
def _before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    context._query_start = time.perf_counter()


@event.listens_for(engine.sync_engine, "after_cursor_execute")
def _after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    started = getattr(context, "_query_start", None)
    if started is None:
        return
    elapsed_ms = (time.perf_counter() - started) * 1000
    if elapsed_ms >= SLOW_QUERY_MS:
        _slow_logger.info(
            "slow query %.1fms: %s",
            elapsed_ms,
            " ".join(statement.split())[:500],
        )

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
