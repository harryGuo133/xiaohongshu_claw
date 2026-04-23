"""
SearchProbe - 搜索探针 + AI-CompetitorAnalyst (Layer 1: 感知层)

搜索特定关键词，分析话题饱和度和差异化空间。
AI-CompetitorAnalyst：深度分析竞品内容，识别差异化机会。
支持真实MCP + Tavily数据和模拟数据降级。
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from ..external.xhs_mcp_client import XHSMCPClient


def _analyze_saturation(feeds: list[dict[str, Any]], keyword: str) -> str:
    if not feeds:
        return "unknown"
    count = len(feeds)
    total_engagement = 0
    for feed in feeds:
        interact = feed.get("interact_info") or {}
        liked = int(interact.get("liked_count") or 0)
        collected = int(interact.get("collected_count") or 0)
        total_engagement += liked + collected * 2
    avg_engagement = total_engagement / max(1, count)
    if count >= 15 and avg_engagement > 300:
        return "high"
    elif count >= 8 or avg_engagement > 100:
        return "medium"
    else:
        return "low"


def _identify_uncovered_angles(feeds: list[dict[str, Any]], keyword: str) -> list[str]:
    existing_angles: set[str] = set()
    for feed in feeds:
        title = str(feed.get("title") or feed.get("desc") or "")
        if any(kw in title for kw in ["入门", "新手", "基础"]):
            existing_angles.add("入门基础")
        if any(kw in title for kw in ["进阶", "高级", "深度"]):
            existing_angles.add("进阶深度")
        if any(kw in title for kw in ["案例", "实战", "真实"]):
            existing_angles.add("真实案例")
        if any(kw in title for kw in ["工具", "软件", "推荐"]):
            existing_angles.add("工具推荐")
        if any(kw in title for kw in ["避坑", "错误", "踩坑"]):
            existing_angles.add("避坑指南")
        if "对比" in title or "vs" in title.lower():
            existing_angles.add("对比分析")
        if any(kw in title for kw in ["数据", "统计", "报告"]):
            existing_angles.add("数据分析")

    all_angles = {
        "入门基础": f"{keyword}零基础入门指南",
        "进阶深度": f"{keyword}进阶技巧深度解析",
        "真实案例": f"{keyword}真实案例复盘",
        "工具推荐": f"{keyword}必备工具清单",
        "避坑指南": f"{keyword}常见误区与避坑",
        "对比分析": f"{keyword}主流方案横向对比",
        "数据分析": f"{keyword}数据驱动的实操方法",
        "反常识": f"关于{keyword}，你可能想错了",
        "个人经验": f"我用{keyword}的真实经历",
        "成本效益": f"{keyword}性价比最高的做法",
    }
    return [desc for key, desc in all_angles.items() if key not in existing_angles][:5]


def _extract_pain_points(feeds: list[dict[str, Any]], keyword: str) -> list[str]:
    pain_keywords = {
        "不知道": "不知道从哪里开始",
        "太难": "操作门槛太高",
        "没效果": "尝试了但没有效果",
        "太贵": "成本太高难以承受",
        "太慢": "见效太慢缺乏耐心",
        "看不懂": "专业术语太多看不懂",
        "没时间": "时间不够难以坚持",
        "怎么": "不清楚具体操作步骤",
        "为什么": "不理解背后的原理",
        "踩坑": "踩过坑不知道如何避免",
    }
    found: Counter = Counter()
    for feed in feeds:
        text = str(feed.get("title") or "") + " " + str(feed.get("desc") or "")
        for kw, desc in pain_keywords.items():
            if kw in text:
                found[desc] += 1
    if found:
        return [pain for pain, _ in found.most_common(4)]
    return [f"缺少{keyword}的可执行步骤", "案例可信度不足，难以参考", "内容太理论，缺乏实操指导"]


def _ai_competitor_analyst(
    keyword: str,
    feeds: list[dict[str, Any]],
    saturation: str,
    uncovered_angles: list[str],
    pain_points: list[str],
) -> dict[str, Any] | None:
    """
    AI-CompetitorAnalyst：深度分析竞品内容图谱

    原始架构要求：
    - 该话题下的内容饱和度（同质化程度）
    - 差异化空间（哪个角度没人做）
    - 互动评论中用户的真实诉求
    - 输出竞品内容图谱
    """
    try:
        from ..external.deepseek_gateway import call_deepseek_json

        # 提取竞品标题样本
        titles = [
            f.get("title", "") or f.get("desc", "")
            for f in feeds[:10]
            if f.get("title") or f.get("desc")
        ]

        # 提取互动数据
        top_posts = sorted(
            feeds,
            key=lambda f: int((f.get("interact_info") or {}).get("liked_count") or 0),
            reverse=True,
        )[:3]
        top_info = [
            {
                "title": p.get("title", ""),
                "likes": (p.get("interact_info") or {}).get("liked_count", 0),
                "collects": (p.get("interact_info") or {}).get("collected_count", 0),
            }
            for p in top_posts
        ]

        prompt = f"""作为竞品内容分析专家，深度分析「{keyword}」话题的竞品内容图谱：

竞品标题样本：
{chr(10).join(f'- {t}' for t in titles[:8])}

TOP3高互动内容：
{top_info}

初步分析：
- 饱和度：{saturation}
- 未覆盖角度：{uncovered_angles[:3]}
- 用户痛点：{pain_points[:3]}

请深度分析：
1. homogeneity_analysis: 内容同质化程度分析（哪些角度已经过度饱和）
2. differentiation_opportunities: 3个具体的差异化机会（要有可执行性）
3. top_performing_pattern: 高互动内容的共同规律（标题结构/内容形式）
4. audience_real_needs: 从互动数据推断的用户真实诉求（2-3条）
5. recommended_strategy: 针对当前竞品格局的内容策略建议（1条核心建议）

返回JSON格式。"""

        result = call_deepseek_json(prompt, role="competitor_analyst")
        result["source"] = "ai"
        return result
    except Exception:
        return None


def _simulate_search_probe(keyword: str) -> dict[str, Any]:
    import random
    return {
        "saturation_level": random.choice(["low", "medium", "high"]),
        "uncovered_angles": [
            f"{keyword}零基础入门指南",
            f"关于{keyword}，你可能想错了",
            f"{keyword}真实案例复盘",
        ],
        "audience_pain_points": ["缺少可执行步骤", "案例可信度不足", "内容太理论，缺乏实操指导"],
        "probe_insights": f"「{keyword}」话题仍有差异化空间，建议从真实案例切入。",
        "feed_count": 0,
        "source": "simulated",
    }


def probe_search(keyword: str, limit: int = 20, use_ai: bool = True) -> dict[str, Any]:
    """
    搜索探针 + AI-CompetitorAnalyst

    Args:
        keyword: 搜索关键词
        limit: 搜索数量
        use_ai: 是否使用AI-CompetitorAnalyst深度分析

    Returns:
        {
            "saturation_level": str,
            "uncovered_angles": [str],
            "audience_pain_points": [str],
            "probe_insights": str,
            "competitor_analysis": dict | None,  # AI竞品图谱
            "top_performing_post": dict | None,  # 最高互动帖子
            "feed_count": int,
            "source": str,
            "error": str | None
        }
    """
    client = XHSMCPClient()

    try:
        result = client.search_feeds(keyword=keyword)

        if isinstance(result, dict) and result.get("isError"):
            content = result.get("content", [])
            error_text = str(content[0].get("text", "")) if content else ""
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
            sim = _simulate_search_probe(keyword)
            sim["error"] = "MCP返回空数据，可能需要登录"
            return sim

        saturation = _analyze_saturation(feeds, keyword)
        uncovered_angles = _identify_uncovered_angles(feeds, keyword)
        pain_points = _extract_pain_points(feeds, keyword)

        # 找最高互动帖子
        top_post = None
        if feeds:
            best = max(
                feeds,
                key=lambda f: int((f.get("interact_info") or {}).get("liked_count") or 0),
            )
            top_post = {
                "title": best.get("title", ""),
                "likes": (best.get("interact_info") or {}).get("liked_count", 0),
                "collects": (best.get("interact_info") or {}).get("collected_count", 0),
                "note_id": best.get("note_id", ""),
            }

        saturation_desc = {
            "low": "竞争较少，是进入的好时机",
            "medium": "竞争适中，差异化切入仍有空间",
            "high": "竞争激烈，需要强差异化才能突围",
        }.get(saturation, "竞争情况未知")
        probe_insights = f"「{keyword}」话题{saturation_desc}，推荐从「{uncovered_angles[0] if uncovered_angles else '真实案例'}」角度切入。"

        output: dict[str, Any] = {
            "saturation_level": saturation,
            "uncovered_angles": uncovered_angles,
            "audience_pain_points": pain_points,
            "probe_insights": probe_insights,
            "top_performing_post": top_post,
            "feed_count": len(feeds),
            "source": "mcp",
        }

        # AI-CompetitorAnalyst 深度分析
        if use_ai:
            output["competitor_analysis"] = _ai_competitor_analyst(
                keyword, feeds, saturation, uncovered_angles, pain_points
            )

        return output

    except Exception as e:
        sim = _simulate_search_probe(keyword)
        sim["error"] = str(e)
        return sim
