"""精确去重（identity_hash）+ 24h 窗口标题模糊聚类（rapidfuzz，ADR-0004）。"""

from datetime import datetime, timedelta, timezone

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from .ingest.base import NormalizedItem
from .store.models import DedupCluster, Item

FUZZY_THRESHOLD = 88
WINDOW_HOURS = 24


def persist_and_dedup(session: Session, items: list[NormalizedItem]) -> list[Item]:
    """写入新条目并做模糊聚类；已存在的 identity_hash 跳过。返回新 Item 列表。"""
    existing_hashes = set(session.execute(select(Item.identity_hash)).scalars())
    new_items: list[Item] = []
    for norm in items:
        if norm.identity in existing_hashes:
            continue
        item = Item(
            identity_hash=norm.identity,
            url_norm=norm.url_norm,
            url=norm.url,
            title=norm.title,
            summary=norm.summary,
            source_id=norm.source_id,
            author=norm.author,
            published_at=norm.published_at,
            score_meta=norm.score_meta,
        )
        session.add(item)
        session.flush()  # 拿 item.id
        new_items.append(item)
        existing_hashes.add(norm.identity)

    _cluster_titles(session, new_items)
    return new_items


def _cluster_titles(session: Session, new_items: list[Item]) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=WINDOW_HOURS)
    recent = session.execute(select(Item).where(Item.fetched_at >= cutoff)).scalars().all()

    for item in new_items:
        best: Item | None = None
        best_score = 0
        for other in recent:
            if other.id == item.id or other.source_id == item.source_id:
                continue
            score = fuzz.token_set_ratio(item.title, other.title)
            if score >= FUZZY_THRESHOLD and score > best_score:
                best, best_score = other, score
        if best is None:
            continue
        cluster_key = best.cluster_key or best.identity_hash[:12]
        item.cluster_key = cluster_key
        cluster = session.get(DedupCluster, cluster_key)
        if cluster:
            cluster.member_count += 1
        else:
            session.add(
                DedupCluster(
                    cluster_key=cluster_key,
                    primary_identity_hash=best.identity_hash,
                    member_count=2,
                )
            )
            best.cluster_key = cluster_key
