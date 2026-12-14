"""规则过滤、热度加权排序与每类条数上限。"""

import math
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .store.models import Item, Rule, Source

# 学习型卡片信息量大，每类收紧到 7 条，保证单卡可读、总阅读时间可控
PER_CATEGORY_CAP = 7
CATEGORY_ORDER = ("ai", "hot", "architecture", "bigdata")


def load_rules(session: Session) -> list[Rule]:
    return list(session.execute(select(Rule).where(Rule.enabled)).scalars())


def apply_rules(items: list[Item], rules: list[Rule]) -> list[Item]:
    excludes = [r.value.lower() for r in rules if r.kind == "exclude"]
    includes = [r.value.lower() for r in rules if r.kind == "include"]
    only_categories = {r.value for r in rules if r.kind == "category_only"}

    out = []
    for item in items:
        blob = f"{item.title} {item.summary}".lower()
        if excludes and any(kw in blob for kw in excludes):
            continue
        if only_categories and item.source.category not in only_categories:
            continue
        if includes and not any(kw in blob for kw in includes):
            continue
        out.append(item)
    return out


def _hotness(item: Item) -> float:
    meta = item.score_meta or {}
    raw = max(
        meta.get("points", 0),
        meta.get("stars_today", 0),
        meta.get("digg", 0),
        meta.get("comments", 0),
        meta.get("interest", 0),
    )
    return math.log1p(raw)


def _recency(item: Item) -> float:
    ref = item.published_at or item.fetched_at
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    age_h = max((datetime.now(timezone.utc) - ref).total_seconds() / 3600, 1.0)
    return 1.0 / (1.0 + age_h / 24.0)  # 半衰期约 1 天


def rank_and_cap(session: Session, items: list[Item]) -> dict[str, list[Item]]:
    sources = {s.id: s for s in session.execute(select(Source)).scalars()}
    for item in items:
        src = sources.get(item.source_id)
        weight = src.weight if src else 1.0
        item.rank_score = weight * (1.0 + _hotness(item)) * (0.5 + _recency(item))

    grouped: dict[str, list[Item]] = {c: [] for c in CATEGORY_ORDER}
    for item in items:
        cat = sources[item.source_id].category if item.source_id in sources else "hot"
        grouped.setdefault(cat, []).append(item)

    result: dict[str, list[Item]] = {}
    for cat, bucket in grouped.items():
        bucket.sort(key=lambda i: i.rank_score, reverse=True)
        result[cat] = bucket[:PER_CATEGORY_CAP]
    return result
