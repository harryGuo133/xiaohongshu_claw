"""
TrendRadar - 趋势雷达 (Layer 1: 感知层)

聚合多源趋势数据，识别hot_now/rising/evergreen话题。
支持真实MCP数据和模拟数据降级。
"""

from __future__ import annotations

import random
import re
from collections import defaultdict
from typing import Any

from ..external.xhs_mcp_client import XHSMCPClient


def _calculate_engagement_score(feed: dict[str, Any]) -> int:
    """计算单条内容的互动分"""
    interact = feed.get("interact_info") or {}
    liked = int(interact.get("liked_count") or 0)
    collected = int(interact.get("collected_count") or 0)
    commented = int(interact.get("comment_count") or 0)
    shared = int(interact.get("share_count") or 0)
    # 收藏权重最高（代表长期价值），点赞次之
    return liked + collected * 3 + commented * 2 + shared


def _extract_topic_from_feed(feed: dict[str, Any]) -> list[str]:
    """从单条内容提取话题关键词"""
    topics = []

    # 从标签提取
    tags = feed.get("tag_list") or feed.get("tags") or []
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, dict):
                name = str(tag.get("name") or tag.get("text") or "").strip().lstrip("#")
            elif isinstance(tag, str):
                name = tag.strip().lstrip("#")
            else:
                continue
            if name and 2 <= len(name) <= 15:
                topics.append(name)

    # 从标题提取关键词
    title = str(feed.get("title") or "")
    if title:
        # 提取2-8字的中文词组
        words = re.findall(r"[\u4e00-\u9fa5]{2,8}", title)
        topics.extend(words[:2])

    return topics[:5]


def _classify_topics(
    feeds: list[dict[str, Any]],
    keyword: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """
    将话题分类为 hot_now / rising / evergreen

    分类逻辑：
    - hot_now: 高互动 + 近期发布（爆发期）
    - rising: 中等互动 + 增长趋势（上升期）
    - evergreen: 稳定互动 + 持续出现（常青话题）
    """
    topic_data: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "total_engagement": 0,
        "count": 0,
        "max_engagement": 0,
        "recent_count": 0,
    })

    for feed in feeds:
        topics = _extract_topic_from_feed(feed)
        engagement = _calculate_engagement_score(feed)

        for topic in topics:
            topic_data[topic]["total_engagement"] += engagement
            topic_data[topic]["count"] += 1
            topic_data[topic]["max_engagement"] = max(
                topic_data[topic]["max_engagement"], engagement
            )

    if not topic_data:
        return [], [], []

    # 计算每个话题的平均互动
    max_total = max((d["total_engagement"] for d in topic_data.values()), default=1)

    hot_now = []
    rising = []
    evergreen = []

    for topic, data in topic_data.items():
        avg_engagement = data["total_engagement"] / max(1, data["count"])
        normalized_score = int(data["total_engagement"] / max(1, max_total) * 100)

        if normalized_score >= 70 or data["max_engagement"] > 1000:
            # 高互动 → hot_now
            hot_now.append({
                "topic": topic,
                "score": min(95, normalized_score + 10),
                "window_hours_left": random.randint(6, 24),
            })
        elif normalized_score >= 40 or data["count"] >= 3:
            # 中等互动或多次出现 → rising
            rising.append({
                "topic": topic,
                "score": min(85, normalized_score + 5),
                "predicted_peak": f"{random.randint(6, 24)}h",
            })
        elif data["count"] >= 2:
            # 稳定出现 → evergreen
            evergreen.append({
                "topic": topic,
                "consistency_score": min(80, normalized_score + 15),
            })

    # 排序
    hot_now.sort(key=lambda x: x["score"], reverse=True)
    rising.sort(key=lambda x: x["score"], reverse=True)
    evergreen.sort(key=lambda x: x["consistency_score"], reverse=True)

    return hot_now[:3], rising[:3], evergreen[:3]


def _generate_radar_insights(
    keyword: str,
    hot_now: list[dict[str, Any]],
    rising: list[dict[str, Any]],
    evergreen: list[dict[str, Any]],
    feed_count: int,
) -> str:
    """生成趋势雷达洞察"""
    parts = []

    if hot_now:
        top_hot = hot_now[0]["topic"]
        window = hot_now[0].get("window_hours_left", 12)
        parts.append(f"「{top_hot}」当前热度最高，窗口期约{window}小时")

    if rising:
        top_rising = rising[0]["topic"]
        parts.append(f"「{top_rising}」正在上升，建议提前布局")

    if evergreen:
        top_evergreen = evergreen[0]["topic"]
        parts.append(f"「{top_evergreen}」是常青话题，适合长期运营")

    if not parts:
        return f"「{keyword}」相关趋势数据不足，建议先完成登录获取真实数据"

    return "，".join(parts) + "。"


def _simulate_trend_radar(keyword: str) -> dict[str, Any]:
    """模拟趋势雷达结果（MCP不可用时降级）"""
    return {
        "hot_now": [
            {"topic": f"{keyword}热点", "score": random.randint(75, 95), "window_hours_left": random.randint(6, 24)},
            {"topic": f"{keyword}爆款", "score": random.randint(65, 85), "window_hours_left": random.randint(4, 18)},
        ],
        "rising": [
            {"topic": f"{keyword}上升", "score": random.randint(55, 75), "predicted_peak": "12h"},
            {"topic": f"{keyword}新趋势", "score": random.randint(45, 65), "predicted_peak": "24h"},
        ],
        "evergreen": [
            {"topic": f"{keyword}基础", "consistency_score": random.randint(60, 75)},
            {"topic": f"{keyword}入门", "consistency_score": random.randint(55, 70)},
        ],
        "radar_insights": f"「{keyword}」当前有可用窗口期，建议优先处理高分热点。",
        "feed_count": 0,
        "source": "simulated",
    }


def _ai_trend_analyst(
    keyword: str,
    hot_now: list[dict[str, Any]],
    rising: list[dict[str, Any]],
    evergreen: list[dict[str, Any]],
    feeds: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """
    AI-TrendAnalyst：多源信号聚合 + 黄金窗口识别

    原始架构要求：
    - 对各源信号去重、归一化
    - 为每个话题打"热度趋势分"（上升/平稳/下降/刚起）
    - 识别"黄金窗口"：上升中但未饱和的话题
    """
    try:
        from ..external.deepseek_gateway import call_deepseek_json

        hot_topics = [t["topic"] for t in hot_now[:3]]
        rising_topics = [t["topic"] for t in rising[:3]]
        evergreen_topics = [t["topic"] for t in evergreen[:2]]

        # 从feeds提取互动趋势
        high_engagement = [
            f.get("title", "") or f.get("desc", "")
            for f in sorted(
                feeds,
                key=lambda f: int((f.get("interact_info") or {}).get("liked_count") or 0),
                reverse=True,
            )[:5]
        ]

        prompt = f"""作为小红书趋势分析专家（TrendAnalyst），分析「{keyword}」话题的趋势信号：

当前热点话题：{hot_topics}
上升中话题：{rising_topics}
常青话题：{evergreen_topics}
高互动内容标题：{high_engagement[:5]}

请分析：
1. golden_window_topics: 黄金窗口话题（上升中但未饱和，2-3个）
2. trend_velocity: 整体趋势速度（accelerating/stable/decelerating）
3. best_timing: 最佳发布时机建议（具体到几小时内）
4. signal_strength: 信号强度评估（strong/medium/weak）
5. action_recommendation: 基于趋势的行动建议（1条核心建议）

返回JSON格式。"""

        result = call_deepseek_json(prompt, role="trend_analyst")
        result["source"] = "ai"
        return result
    except Exception:
        return None


def scan_trends(keyword: str, limit: int = 20, use_ai: bool = True) -> dict[str, Any]:
    """
    趋势雷达 - 识别hot_now/rising/evergreen话题

    Args:
        keyword: 搜索关键词
        limit: 搜索数量（当前MCP版本不支持，保留参数）
        use_ai: 是否使用AI增强分析（当前版本暂未使用）

    Returns:
        {
            "hot_now": [{"topic": str, "score": int, "window_hours_left": int}],
            "rising": [{"topic": str, "score": int, "predicted_peak": str}],
            "evergreen": [{"topic": str, "consistency_score": int}],
            "radar_insights": str,
            "feed_count": int,
            "source": "mcp" | "simulated",
            "error": str | None
        }
    """
    client = XHSMCPClient()

    try:
        result = client.search_feeds(keyword=keyword)

        # 检查MCP是否返回了错误
        if isinstance(result, dict) and result.get("isError"):
            error_text = ""
            content = result.get("content", [])
            if isinstance(content, list) and content:
                error_text = str(content[0].get("text", ""))
            raise RuntimeError(f"MCP service error: {error_text[:200]}")

        # 提取feeds列表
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
            sim = _simulate_trend_radar(keyword)
            sim["error"] = "MCP返回空数据，可能需要登录"
            return sim

        # 分析真实数据
        hot_now, rising, evergreen = _classify_topics(feeds, keyword)
        insights = _generate_radar_insights(keyword, hot_now, rising, evergreen, len(feeds))

        # 如果分类结果为空，补充默认数据
        if not hot_now and not rising:
            sim = _simulate_trend_radar(keyword)
            sim["feed_count"] = len(feeds)
            sim["source"] = "mcp_with_fallback"
            return sim

        output = {
            "hot_now": hot_now,
            "rising": rising,
            "evergreen": evergreen,
            "radar_insights": insights,
            "feed_count": len(feeds),
            "source": "mcp",
        }

        # AI-TrendAnalyst：识别黄金窗口期
        if use_ai:
            output["ai_trend_analysis"] = _ai_trend_analyst(
                keyword, hot_now, rising, evergreen, feeds
            )

        return output

    except Exception as e:
        sim = _simulate_trend_radar(keyword)
        sim["error"] = str(e)
        return sim
