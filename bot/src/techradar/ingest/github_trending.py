"""T2 自研：GitHub Trending 静态 HTML 适配，失败由 runner 降级到 RSSHub 路由。"""

from bs4 import BeautifulSoup
import httpx

from .base import Adapter, NormalizedItem


class GitHubTrendingAdapter(Adapter):
    async def fetch(self, client: httpx.AsyncClient) -> list[NormalizedItem]:
        url = "https://github.com/trending"
        if lang := self.config.get("language"):
            url = f"{url}/{lang}"
        resp = await self.http_get(client, url)
        soup = await _parse(resp.text)
        rows = soup.select("article.Box-row")
        if not rows:
            raise ValueError("github trending parsed 0 rows: page structure changed")

        items = []
        for row in rows[: int(self.config.get("top_n", 25))]:
            link = row.select_one("h2 a")
            if not link:
                continue
            repo = " ".join(link.get_text(" ", strip=True).split()).replace(" / ", "/")
            desc_el = row.select_one("p")
            stars_today = 0
            span = row.select_one("span.d-inline-block.float-sm-right")
            if span and "today" in span.get_text():
                digits = "".join(ch for ch in span.get_text() if ch.isdigit())
                stars_today = int(digits or 0)
            items.append(
                NormalizedItem(
                    source_id=self.source_id,
                    title=repo,
                    url=f"https://github.com{link.get('href')}",
                    summary=desc_el.get_text(" ", strip=True) if desc_el else "",
                    score_meta={"stars_today": stars_today},
                ).normalized()
            )
        return items


async def _parse(html: str) -> BeautifulSoup:
    import asyncio

    return await asyncio.to_thread(BeautifulSoup, html, "lxml")
