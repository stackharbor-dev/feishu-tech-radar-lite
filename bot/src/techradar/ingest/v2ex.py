"""V2EX 官方热点接口（注意频控：单窗口只拉一次，runner 层不重复调度）。"""

import httpx

from .base import Adapter, NormalizedItem


class V2EXAdapter(Adapter):
    async def fetch(self, client: httpx.AsyncClient) -> list[NormalizedItem]:
        resp = await self.http_get(client, "https://www.v2ex.com/api/topics/hot.json")
        data = resp.json()
        items = []
        for t in data[: int(self.config.get("top_n", 20))]:
            items.append(
                NormalizedItem(
                    source_id=self.source_id,
                    title=t.get("title", "").strip(),
                    url=t.get("url", ""),
                    summary=(t.get("content") or "")[:200],
                    author=(t.get("member") or {}).get("username", ""),
                    score_meta={"replies": t.get("replies", 0), "node": (t.get("node") or {}).get("title", "")},
                ).normalized()
            )
        return items
