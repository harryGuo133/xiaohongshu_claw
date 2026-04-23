"""
FeedScanner - 信息流扫描器 (Layer 1: 感知层)

扫描小红书信息流，提取热门话题和结构模式。
支持真实MCP数据和模拟数据降级。
"""

from __future__ import annotations

import re
from typing import Any

from ..external.xhs_mcp_client import XHSMCPClient


# 常见标题结构模式
_STRUCTURE_PATTERNS = {
    "数字清单": re.compile(r"[0-9０-９]+\s*[个条点步]|第[一二三四五六七八九十]+"),
    "提问式": re.compile(r"[？?]|为什么|怎么|如何|是否|有没有"),
    "对比式": re.compile(r"vs|VS|对比|区别|还是|or|OR"),
    "反差式": re.compile(r"没想到|竟然|居然|原来|才发现|真相"),
    "干货型": re.compile(r"干货|攻略|教程|指南|方法|技巧|秘诀"),
    "情感共鸣": re.compile(r"我|你|我们|心酸|感动|崩溃|治愈|emo"),
    "结果导向": re.compile(r"天|周|月|年|后|了|成功|实现|达到"),
}


def _analyze_title_structures(feeds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """分析标题结构模式频率"""
    pattern_counts: dict[str, int] = {k: 0 for k in _STRUCTURE_PATTERNS}
    engagement_by_pattern: dict[str, list[int]] = {k: [] for k in _STRUCTURE_PATTERNS}

    for feed in feeds:
        title = str(feed.get("title") or feed.get("desc") or "")
        if not title:
            continue

        # 获取互动数据
        interact = feed.get("interact_info") or {}
        liked = int(interact.get("liked_count") or interact.get("like_count") or 0)
        collected = int(interact.get("collected_count") or interact.get("collect_count") or 0)
        engagement = liked + collected * 2  # 收藏权重更高

        for pattern_name, pattern_re in _STRUCTURE_PATTERNS.items():
            if pattern_re.search(title):
                pattern_counts[pattern_name] += 1
                engagement_by_pattern[pattern_name].append(engagement)

    result = []
    for pattern_name, count in sorted(pattern_counts.items(), key=lambda x: x[1], reverse=True):
        if count == 0:
            continue
        engagements = engagement_by_pattern[pattern_name]
        avg_engagement = int(sum(engagements) / len(engagements)) if engagements else 0
        result.append({
            "pattern": pattern_name,
            "frequency": count,
            "avg_engagement": avg_engagement,
        })

    return result[:6]  # 返回前6个


def _extract_hot_topics(feeds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """从信息流中提取热门话题"""
    topic_scores: dict[str, int] = {}

    for feed in feeds:
        # 提取标签
        tags = feed.get("tag_list") or feed.get("tags") or []
        if isinstance(tags, list):
            for tag in tags:
                tag_name = ""
                if isinstance(tag, dict):
                    tag_name = str(tag.get("name") or tag.get("text") or "").strip()
                elif isinstance(tag, str):
                    tag_name = tag.strip().lstrip("#")

                if tag_name and len(tag_name) <= 20:
                    interact = feed.get("interact_info") or {}
                    liked = int(interact.get("liked_count") or 0)
                    collected = int(interact.get("collected_count") or 0)
                    score = liked + collected * 2
                    topic_scores[tag_name] = topic_scores.get(tag_name, 0) + score

        # 从标题提取关键词（简单方式）
        title = str(feed.get("title") or "")
        if title:
            interact = feed.get("interact_info") or {}
            liked = int(interact.get("liked_count") or 0)
            # 提取2-6字的词组作为潜在话题
            words = re.findall(r"[\u4e00-\u9fa5]{2,6}", title)
            for word in words[:3]:  # 每个标题最多取3个词
                topic_scores[word] = topic_scores.get(word, 0) + liked // 10

    # 排序并返回
    sorted_topics = sorted(topic_scores.items(), key=lambda x: x[1], reverse=True)
    result = []
    for topic, score in sorted_topics[:8]:
        # 将原始分数转换为0-100的动量分
        momentum = min(95, max(30, int(score / max(1, sorted_topics[0][1]) * 100))) if sorted_topics else 50
        result.append({"topic": topic, "momentum": momentum})

    return result


def _generate_feed_insights(
    structures: list[dict[str, Any]],
    hot_topics: list[dict[str, Any]],
    feed_count: int,
) -> str:
    """生成信息流洞察摘要"""
    parts = []

    if structures:
        top_structure = structures[0]["pattern"]
        parts.append(f"高互动内容以「{top_structure}」结构为主")

    if hot_topics:
        top_topics = "、".join([t["topic"] for t in hot_topics[:3]])
        parts.append(f"热门话题集中在{top_topics}")

    if feed_count > 0:
        parts.append(f"本次扫描{feed_count}条内容")

    if not parts:
        return "信息流数据不足，建议先完成登录"

    return "，".join(parts) + "。"


def _simulate_feed_scan(limit: int) -> dict[str, Any]:
    """模拟信息流扫描结果（MCP不可用时降级）"""
    import random
    rows = [f"热门话题{i}" for i in range(1, max(3, min(limit, 8)) + 1)]
    return {
        "trending_structures": [
            {"pattern": "数字清单", "frequency": 4, "avg_engagement": 78},
            {"pattern": "干货型", "frequency": 3, "avg_engagement": 65},
            {"pattern": "提问式", "frequency": 2, "avg_engagement": 55},
        ],
        "hot_topics": [
            {"topic": t, "momentum": random.randint(55, 95)}
            for t in rows[:4]
        ],
        "feed_insights": "近期高互动内容集中在清单型与反差型标题，建议优先布局实操话题。",
        "feed_count": 0,
        "source": "simulated",
    }


def scan_feeds(limit: int = 20, use_ai: bool = True) -> dict[str, Any]:
    """
    扫描小红书信息流，并用 AI-FeedAnalyst 深度分析

    Args:
        limit: 扫描数量
        use_ai: 是否使用AI增强分析

    Returns:
        {
            "trending_structures": [...],
            "hot_topics": [...],
            "feed_insights": str,
            "ai_analysis": dict | None,  # AI深度分析结果
            "feed_count": int,
            "source": "mcp" | "simulated",
            "error": str | None
        }
    """
    client = XHSMCPClient()

    try:
        result = client.list_feeds()

        if isinstance(result, dict) and result.get("isError"):
            error_text = ""
            content = result.get("content", [])
            if isinstance(content, list) and content:
                error_text = str(content[0].get("text", ""))
            raise RuntimeError(f"MCP service error: {error_text[:200]}")

        feeds: list[dict[str, Any]] = []
        if isinstance(result, dict):
            feeds = result.get("feeds") or result.get("items") or result.get("data") or []
            if not feeds and isinstance(result.get("content"), list):
                import json
                for item in result["content"]:
                    if isinstance(item, dict) and item.get("type") == "text":
                        try:
                            parsed = json.loads(item["text"])
                            if isinstance(parsed, list):
                                feeds = parsed
                            elif isinstance(parsed, dict):
                                feeds = parsed.get("feeds") or parsed.get("items") or []
                        except Exception:
                            pass

        if not feeds:
            sim = _simulate_feed_scan(limit)
            sim["source"] = "simulated"
            sim["error"] = "MCP返回空数据，可能需要登录"
            return sim

        structures = _analyze_title_structures(feeds)
        hot_topics = _extract_hot_topics(feeds)
        insights = _generate_feed_insights(structures, hot_topics, len(feeds))

        output = {
            "trending_structures": structures,
            "hot_topics": hot_topics,
            "feed_insights": insights,
            "feed_count": len(feeds),
            "source": "mcp",
        }

        # AI-FeedAnalyst 深度分析
        if use_ai and feeds:
            output["ai_analysis"] = _ai_feed_analyst(feeds, structures, hot_topics)

        return output

    except Exception as e:
        sim = _simulate_feed_scan(limit)
        sim["error"] = str(e)
        return sim


def _ai_feed_analyst(
    feeds: list[dict[str, Any]],
    structures: list[dict[str, Any]],
    hot_topics: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """AI-FeedAnalyst：深度分析信息流，识别传播钩子和内容形态"""
    try:
        from ..external.deepseek_gateway import call_deepseek_json
        titles = [f.get("title", "") or f.get("desc", "") for f in feeds[:10] if f.get("title") or f.get("desc")]
        top_structure = structures[0]["pattern"] if structures else "未知"
        top_topics_str = [t["topic"] for t in hot_topics[:5]]

        prompt = f"""分析以下小红书信息流数据，识别高曝光内容的传播规律：

热门标题样本：
{chr(10).join(f'- {t}' for t in titles[:8])}

主要结构模式：{top_structure}
热门话题：{top_topics_str}

请分析：
1. transmission_hooks: 触发分享的情感点/信息点（2-3个）
2. content_formats: 主要内容形态分布（数字列表/故事型/反问型/数据型）
3. emerging_signals: 正在上升的新信号（1-2个）
4. recommended_angles: 基于当前信息流，推荐的差异化切入角度（2个）

返回JSON格式。"""

        result = call_deepseek_json(prompt, role="feed_analyst")
        return result
    except Exception:
        return None
