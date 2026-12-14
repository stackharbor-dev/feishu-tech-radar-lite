"""T1 通用 RSS/Atom 适配器与 T3 RSSHub 兜底适配器。"""

import asyncio
import calendar
from datetime import datetime, timezone

import feedparser
import httpx

from .base import Adapter, NormalizedItem
from .normalize import ARXIV_WINDOW_LIMIT, arxiv_interest_score


def _entry_dt(entry) -> datetime | None:
    # feedparser 的 struct 是 UTC，必须用 timegm；mktime 会按容器本地时区偏移
    for key in ("published_parsed", "updated_parsed"):
        struct = entry.get(key)
        if struct:
            return datetime.fromtimestamp(calendar.timegm(struct), tz=timezone.utc)
    return None


class FeedAdapter(Adapter):
    """官方 RSS/Atom。config: {interest_filter: bool, window_limit: int}"""

    async def fetch(self, client: httpx.AsyncClient) -> list[NormalizedItem]:
        resp = await self.http_get(client, self.config["feed_url"])
        resp.raise_for_status()
        if len(resp.content) > 5 * 1024 * 1024:
            raise ValueError("feed response exceeds 5MB guard")
        parsed = await asyncio.to_thread(feedparser.parse, resp.content)
        if parsed.bozo and not parsed.entries:
            raise ValueError(f"feed parse failed: {parsed.bozo_exception!r}")

        items: list[NormalizedItem] = []
        for entry in parsed.entries:
            url = entry.get("link", "")
            title = entry.get("title", "").strip()
            if not url or not title:
                continue
            text = f"{title} {entry.get('summary', '')}"
            if self.config.get("interest_filter"):
                score = arxiv_interest_score(text)
                if score == 0:
                    continue
            else:
                score = 1
            items.append(
                NormalizedItem(
                    source_id=self.source_id,
                    title=title,
                    url=url,
                    summary=_strip_html(entry.get("summary", ""))[:500],
                    author=entry.get("author", ""),
                    published_at=_entry_dt(entry),
                    score_meta={"interest": score},
                ).normalized()
            )

        if self.config.get("interest_filter"):
            items.sort(key=lambda i: i.score_meta.get("interest", 0), reverse=True)
            items = items[: self.config.get("window_limit", ARXIV_WINDOW_LIMIT)]
        # 通用条目上限，防止大 feed（如 OpenAI 千条级）压垮入库与摘要批次
        max_items = int(self.config.get("max_items", 30))
        return items[:max_items]


class RSSHubAdapter(Adapter):
    """T3 兜底：config: {route: '/github/trending/daily'}，拼 rsshub base 后按 feed 解析。"""

    def __init__(self, source_id: str, config: dict, rsshub_base_url: str):
        super().__init__(source_id, config)
        self._delegate = FeedAdapter(
            source_id, {"feed_url": f"{rsshub_base_url.rstrip('/')}{config['route']}"}
        )

    async def fetch(self, client: httpx.AsyncClient) -> list[NormalizedItem]:
        return await self._delegate.fetch(client)


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    from bs4 import BeautifulSoup

    return BeautifulSoup(raw, "lxml").get_text(" ", strip=True)
