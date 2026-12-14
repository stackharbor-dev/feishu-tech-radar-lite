"""按 sources.kind 分发适配器；新增源类型在此注册（ADR-0006 同步补测）。"""

from .base import Adapter
from .feed import FeedAdapter, RSSHubAdapter
from .github_trending import GitHubTrendingAdapter
from .hackernews import HackerNewsAdapter
from .juejin import JuejinAdapter
from .v2ex import V2EXAdapter


def build_adapter(kind: str, source_id: str, params: dict, rsshub_enabled: bool, rsshub_base_url: str) -> Adapter:
    if kind == "feed":
        return FeedAdapter(source_id, params)
    if kind == "api" and source_id == "src-hn":
        return HackerNewsAdapter(source_id, params)
    if kind == "api" and source_id == "src-v2ex":
        return V2EXAdapter(source_id, params)
    if kind == "html" and source_id == "src-gh-trending":
        return GitHubTrendingAdapter(source_id, params)
    if kind == "json" and source_id == "src-juejin":
        return JuejinAdapter(source_id, params)
    if kind == "rsshub":
        if not rsshub_enabled:
            raise KeyError("rsshub disabled")
        return RSSHubAdapter(source_id, params, rsshub_base_url)
    raise KeyError(f"no adapter for source={source_id} kind={kind}")
