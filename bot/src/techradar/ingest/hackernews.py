"""Hacker News 官方 Firebase API：topstories 取前 N 条按分排序。"""

import asyncio

import httpx

from .base import Adapter, NormalizedItem

API = "https://hacker-news.firebaseio.com/v0"


class HackerNewsAdapter(Adapter):
    async def fetch(self, client: httpx.AsyncClient) -> list[NormalizedItem]:
        top_n = int(self.config.get("top_n", 30))
        resp = await self.http_get(client, f"{API}/topstories.json")
        ids = resp.json()[:top_n]

        async def _one(item_id: int) -> NormalizedItem | None:
            r = await self.http_get(client, f"{API}/item/{item_id}.json")
            data = r.json() or {}
            if data.get("type") != "story" or data.get("dead") or data.get("deleted"):
                return None
            url = data.get("url") or f"https://news.ycombinator.com/item?id={item_id}"
            return NormalizedItem(
                source_id=self.source_id,
                title=data.get("title", "").strip(),
                url=url,
                summary=f"HN {data.get('score', 0)} 分，{data.get('descendants', 0)} 评论",
                author=data.get("by", ""),
                score_meta={"points": data.get("score", 0), "comments": data.get("descendants", 0)},
            ).normalized()

        results = await asyncio.gather(*[_one(i) for i in ids])
        items = [i for i in results if i]
        items.sort(key=lambda i: i.score_meta.get("points", 0), reverse=True)
        return items
