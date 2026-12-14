"""适配器协议与统一 HTTP 客户端：每源独立超时/重试/熔断隔离。"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

import httpx
from pydantic import BaseModel, Field
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

from ..logging_setup import get_logger
from .normalize import identity_hash, normalize_url

log = get_logger("techradar.ingest")

USER_AGENT = "feishu-tech-radar/0.1 (+local research bot; contact=bot-owner)"
DEFAULT_TIMEOUT = httpx.Timeout(connect=8.0, read=15.0, write=10.0, pool=5.0)
MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # /加源 抓取大小护栏（TECH-ROUTE 9）


class NormalizedItem(BaseModel):
    source_id: str
    title: str
    url: str
    summary: str = ""
    author: str = ""
    published_at: datetime | None = None
    score_meta: dict[str, Any] = Field(default_factory=dict)

    def normalized(self) -> "NormalizedItem":
        self.url = normalize_url(self.url)
        return self

    @property
    def url_norm(self) -> str:
        return normalize_url(self.url)

    @property
    def identity(self) -> str:
        return identity_hash(self.source_id, self.url_norm)


class Adapter(ABC):
    """每个源一个适配器实例；fetch 抛异常由 runner 隔离记录，不阻塞其他源。"""

    def __init__(self, source_id: str, config: dict[str, Any]):
        self.source_id = source_id
        self.config = config or {}

    @abstractmethod
    async def fetch(self, client: httpx.AsyncClient) -> list[NormalizedItem]:
        """返回归一化条目；内部不做跨源去重。"""

    async def http_get(self, client: httpx.AsyncClient, url: str, **kwargs) -> httpx.Response:
        @retry(
            reraise=True,
            stop=stop_after_attempt(3),
            wait=wait_exponential_jitter(max=20),
            retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        )
        async def _do() -> httpx.Response:
            resp = await client.get(url, **kwargs)
            if resp.status_code >= 500:
                resp.raise_for_status()
            return resp

        return await _do()


def make_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=DEFAULT_TIMEOUT,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"},
        follow_redirects=True,
        max_redirects=2,
    )
