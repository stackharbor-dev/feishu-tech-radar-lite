"""URL 规范化、身份哈希与 arXiv 兴趣词匹配。"""

import hashlib
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# 营销跟踪参数，归一化时剥除（TECH-ROUTE 4.2）
_TRACKING_PREFIXES = ("utm_",)
_TRACKING_KEYS = {"spm", "from", "share_source", "share_medium", "share_campaign", "fbclid", "gclid"}

# arXiv cs.AI 初始兴趣词（2026-12-13 用户确认，TECH-ROUTE 第 6 节）
ARXIV_STRONG = (
    "agent",
    "multi-agent",
    "multiagent",
    "tool use",
    "tool-use",
    "agentic",
    "llm",
    "reasoning",
    "rag",
    "retrieval-augmented",
)
ARXIV_MEDIUM = (
    "software architecture",
    "distributed system",
    "data architecture",
    "lakehouse",
    "streaming",
    "llm application",
    "ai agent",
)
ARXIV_WEAK = ("python",)
ARXIV_WINDOW_LIMIT = 5


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    # 剥离协议默认端口：https:443 / http:80
    if ":" in host:
        hostname, _, port = host.rpartition(":")
        if (parts.scheme.lower() == "https" and port == "443") or (
            parts.scheme.lower() == "http" and port == "80"
        ):
            host = hostname
    kept = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if not k.lower().startswith(_TRACKING_PREFIXES) and k.lower() not in _TRACKING_KEYS
    ]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower() or "https", host, path, urlencode(kept), ""))


def identity_hash(source_id: str, normalized_url: str) -> str:
    return hashlib.sha256(f"{source_id}|{normalized_url}".encode("utf-8")).hexdigest()


def arxiv_interest_score(text: str) -> int:
    """返回兴趣权重分；0 表示不命中。弱词需与强/中词共现。"""
    blob = text.lower()
    strong = sum(1 for w in ARXIV_STRONG if w in blob)
    medium = sum(1 for w in ARXIV_MEDIUM if w in blob)
    weak = any(w in blob for w in ARXIV_WEAK)
    score = strong * 3 + medium * 2
    if weak and score > 0:
        score += 1
    return score
