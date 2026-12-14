"""并发抓取编排：单源异常隔离，返回条目与每源健康状态。"""

import asyncio
from datetime import datetime, timezone

import httpx
from sqlalchemy import select

from ..logging_setup import get_logger
from ..store.db import session_scope
from ..store.models import Source
from .base import NormalizedItem, make_http_client
from .registry import build_adapter

log = get_logger("techradar.runner")


async def fetch_sources(settings) -> tuple[list[NormalizedItem], dict[str, dict]]:
    """读取 sources 表当前配置（热生效），并发抓取。"""
    with session_scope() as session:
        rows = session.execute(select(Source).where(Source.enabled, ~Source.deleted)).scalars().all()
        sources = [(r.id, r.kind, r.category, dict(r.params or {})) for r in rows]

    health: dict[str, dict] = {}
    items: list[NormalizedItem] = []

    async with make_http_client() as client:
        sem = asyncio.Semaphore(6)

        async def _one(src_id: str, kind: str, category: str, params: dict) -> None:
            async with sem:
                try:
                    adapter = build_adapter(
                        kind, src_id, params, settings.rsshub_enabled, settings.rsshub_base_url
                    )
                    got = await adapter.fetch(client)
                    items.extend(got)
                    health[src_id] = {"status": "healthy", "count": len(got)}
                    _mark_health(src_id, "healthy")
                except Exception as exc:  # 单源故障不阻塞出报
                    log.warning("source_fetch_failed", source=src_id, error=str(exc)[:200])
                    health[src_id] = {"status": "degraded", "error": str(exc)[:200]}
                    _mark_health(src_id, "degraded")

        await asyncio.gather(*[_one(sid, kind, cat, params) for sid, kind, cat, params in sources])

    log.info("fetch_done", sources=len(sources), items=len(items), degraded=sum(
        1 for h in health.values() if h["status"] == "degraded"))
    return items, health


def _mark_health(source_id: str, status: str) -> None:
    with session_scope() as session:
        row = session.get(Source, source_id)
        if not row:
            return
        row.status = status
        if status == "healthy":
            row.last_success_at = datetime.now(timezone.utc)
