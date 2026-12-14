"""飞书学习型卡片渲染：每个分类一张总览卡，每条含核心内容/要点/学习价值。

设计目标（2026-12-13 用户反馈）：打开卡片即可学习，无需逐条点原文。
拆卡按真实 JSON 字节估算，单类超限时续卡并标注序号。
"""

from ..pipeline import CATEGORY_TITLES, DigestReport

CARD_BYTE_LIMIT = 26_000  # 飞书卡片 content 限额约 30KB，预留余量
MAX_CARDS = 8


def _item_block(cat: str, en, idx: int) -> dict:
    multi = f" ×{en.source_count}源" if en.source_count > 1 else ""
    ad_tag = "｜📢营销" if en.digest and en.digest.get("ad") else ""
    head = f"**[{idx}] {en.title}**（{en.source_name}{multi}{ad_tag}）"

    lines = [head]
    d = en.digest or {}
    if d.get("summary"):
        lines.append(d["summary"])
    if d.get("content"):
        lines.append(d["content"])
    points = d.get("key_points") or []
    for p in points:
        lines.append(f"• {p}")
    if d.get("takeaway"):
        lines.append(f"🔧 工程改造：{d['takeaway']}")
    if not d.get("summary"):
        # 降级时退回原始摘要，保证至少有内容
        if en.raw_summary:
            lines.append(en.raw_summary[:200])
        lines.append("（本条摘要暂不可用，可点原文查看）")
    lines.append(f"[📖 原文深挖]({en.url})")
    return {"tag": "div", "text": {"tag": "lark_md", "content": "\n".join(lines)}}


def _build_card(title: str, note: str, elements: list[dict], with_buttons: bool) -> dict:
    card: dict = {
        "config": {"wide_screen_mode": True},
        "header": {
            "title": {"tag": "plain_text", "content": title},
            "template": "blue",
        },
        "elements": elements,
    }
    if note:
        card["elements"] = [
            {"tag": "div", "text": {"tag": "lark_md", "content": note}},
            {"tag": "hr"},
        ] + elements
    if with_buttons:
        card["elements"].append({"tag": "hr"})
        card["elements"].append(
            {
                "tag": "action",
                "actions": [
                    {"tag": "button", "text": {"tag": "plain_text", "content": "只看 Agent"},
                     "type": "primary", "value": {"action": "filter", "category": "ai"}},
                    {"tag": "button", "text": {"tag": "plain_text", "content": "只看架构"},
                     "type": "default", "value": {"action": "filter", "category": "architecture"}},
                    {"tag": "button", "text": {"tag": "plain_text", "content": "全部"},
                     "type": "default", "value": {"action": "filter", "category": "all"}},
                ],
            }
        )
    return card


def render_cards(report: DigestReport) -> list[dict]:
    note = (
        f"共 {report.total()} 条｜{report.tokens_in}/{report.tokens_out} tok"
        + ("｜⚠️部分摘要降级" if report.llm_degraded else "")
        + ("｜补推" if report.makeup else "")
    )
    stamp = report.generated_at.astimezone().strftime("%m-%d %H:%M")
    cards: list[dict] = []
    first = True
    index = 1

    for cat, bucket in report.grouped.items():
        if not bucket:
            continue
        cat_title = CATEGORY_TITLES[cat]
        elements: list[dict] = [
            {"tag": "div", "text": {"tag": "lark_md", "content": f"**{cat_title}（{len(bucket)}）**"}},
            {"tag": "hr"},
        ]
        part = 1
        for en in bucket:
            block = _item_block(cat, en, index)
            index += 1
            candidate = elements + [block, {"tag": "hr"}]
            if _json_bytes(candidate) > CARD_BYTE_LIMIT and len(elements) > 2:
                # 当前卡装不下，封卡后续卡
                title = f"技术雷达 · {report.window} · {cat_title}" + (f"（{part}）" if part > 1 else "")
                cards.append(_build_card(title, note if first else "", elements, first))
                first = False
                part += 1
                elements = [
                    {"tag": "div", "text": {"tag": "lark_md", "content": f"**{cat_title}（续 {part}）**"}},
                    {"tag": "hr"},
                    block, {"tag": "hr"},
                ]
            else:
                elements = candidate
        title = f"技术雷达 · {report.window} · {stamp} · {cat_title}" + (f"（{part}）" if part > 1 else "")
        cards.append(_build_card(title, note if first else "", elements, first))
        first = False

    if not cards:
        cards.append(_build_card(f"技术雷达 · {report.window} · {stamp}", note, [
            {"tag": "div", "text": {"tag": "lark_md", "content": "本窗口暂无新条目"}}
        ], True))
    return cards[:MAX_CARDS]


def _json_bytes(obj: dict | list) -> int:
    import json

    return len(json.dumps(obj, ensure_ascii=False).encode("utf-8"))
