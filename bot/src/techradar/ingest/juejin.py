"""T2 自研：掘金推荐流 JSON。接口参数可能变更，失败回退 RSSHub（ADR-0005）。"""

import httpx

from .base import Adapter, NormalizedItem

ENDPOINT = "https://api.juejin.cn/recommend_api/v1/article/recommend_all_feed"


class JuejinAdapter(Adapter):
    async def fetch(self, client: httpx.AsyncClient) -> list[NormalizedItem]:
        payload = {
            "id_type": 2600,
            "sort_type": 200,  # 推荐
            "cursor": "0",
            "limit": int(self.config.get("top_n", 20)),
        }
        # 推荐流是 POST 接口，直接走 client（统一 UA/超时仍生效）
        resp = await client.post(ENDPOINT, json=payload)
        resp.raise_for_status()
        data = resp.json()
        if data.get("err_no") not in (0, None):
            raise ValueError(f"juejin api error: {data.get('err_msg')}")

        items = []
        for row in data.get("data", []):
            info = row.get("item_info") or {}
            if info.get("item_type") != 2:  # 2=文章
                continue
            article_id = info.get("item_id")
            items.append(
                NormalizedItem(
                    source_id=self.source_id,
                    title=info.get("article_info", {}).get("title", "").strip(),
                    url=f"https://juejin.cn/post/{article_id}",
                    summary=info.get("article_info", {}).get("brief_content", "")[:200],
                    author=(info.get("author_user_info") or {}).get("user_name", ""),
                    score_meta={"digg": info.get("article_info", {}).get("digg_count", 0)},
                ).normalized()
            )
        items.sort(key=lambda i: i.score_meta.get("digg", 0), reverse=True)
        return items
