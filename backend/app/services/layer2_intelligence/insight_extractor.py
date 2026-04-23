"""
InsightExtractor - AI洞察提炼师 (Layer 2: 智能层)

从感知层数据 + Tavily搜索结果中提炼关键洞察：
- 硬信息提取（可直接引用的数据/事件）
- 独家角度识别（其他帖子没提到的）
- 情感触发点（读者共鸣/愤怒/向往的点）
- 争议点（可引发讨论的矛盾面）
- 150字核心摘要（供 DraftComposer 直接使用）
"""

from typing import Any, Dict, List

from ..external.deepseek_gateway import call_deepseek_json


def _fetch_tavily_context(topic: str, max_results: int = 3) -> str:
    """从 Tavily 获取话题相关的网络信息（带缓存，同一话题24小时内不重复调用）"""
    try:
        # 先检查 Redis 缓存
        cache_key = f"tavily:context:{topic[:50]}"
        try:
            from ...cache import cache_get_json, cache_set_json
            cached = cache_get_json(cache_key)
            if cached and isinstance(cached, dict) and cached.get("content"):
                return str(cached["content"])
        except Exception:
            pass

        from ..external.tavily_client import search_tavily
        results = search_tavily(f"{topic} 小红书 2024", max_results=max_results)
        if not results:
            return ""
        snippets = []
        for r in results[:3]:
            title = r.get("title", "")
            content = r.get("content", "") or r.get("snippet", "")
            if title or content:
                snippets.append(f"- {title}: {content[:150]}")
        context = "\n".join(snippets)

        # 写入缓存，24小时有效
        try:
            cache_set_json(cache_key, {"content": context}, ttl_sec=86400)
        except Exception:
            pass

        return context
    except Exception:
        return ""


def extract_insights(
    topic: str,
    perception_data: Dict[str, Any],
    use_ai: bool = True,
) -> Dict[str, Any]:
    """
    从感知数据 + Tavily 中提炼洞察

    Args:
        topic: 话题
        perception_data: 感知层数据（FeedScanner/SearchProbe输出）
        use_ai: 是否使用AI

    Returns:
        InsightBundle {
            key_facts, unique_angles, emotional_hooks,
            controversy_seeds, condensed_brief
        }
    """
    if not use_ai:
        return {
            "key_facts": [f"{topic}近24小时讨论量上升", "用户更关注可执行步骤"],
            "unique_angles": ["反常识切入", "对比验证切入"],
            "emotional_hooks": ["担心踩坑", "希望立刻见效"],
            "controversy_seeds": ["旧方法是否仍有效"],
            "condensed_brief": f"{topic}适合用短句+步骤化输出，优先讲可落地动作。",
        }

    # 获取 Tavily 网络信息
    tavily_context = _fetch_tavily_context(topic)

    # 提取感知层关键信息
    perception_summary = ""
    if isinstance(perception_data, dict):
        hot_topics = perception_data.get("hot_topics", [])
        if hot_topics:
            perception_summary += f"热门话题: {[t.get('topic', '') for t in hot_topics[:3]]}\n"
        feed_insights = perception_data.get("feed_insights", "")
        if feed_insights:
            perception_summary += f"信息流洞察: {feed_insights}\n"
        uncovered = perception_data.get("uncovered_angles", [])
        if uncovered:
            perception_summary += f"未覆盖角度: {uncovered[:3]}\n"

    # 构建 prompt（避免 f-string 嵌套 \n 的语法问题）
    tavily_section = f"网络信息：\n{tavily_context}" if tavily_context else ""
    perception_section = f"平台感知数据：\n{perception_summary}" if perception_summary else ""

    prompt = f"""分析以下小红书话题，提炼可执行的内容洞察：

话题：{topic}

{tavily_section}

{perception_section}

请提炼：
1. key_facts: 3-5个关键事实（优先使用网络信息中的具体数据/事件）
2. unique_angles: 2-3个差异化切入角度（其他内容没覆盖的）
3. emotional_hooks: 2-3个情感触发点（读者会产生共鸣/担忧/向往的点）
4. controversy_seeds: 1-2个争议点（可引发讨论的矛盾面）
5. condensed_brief: 150字内核心摘要（供创作直接使用）

返回JSON格式。"""

    system_prompt = """你是小红书内容策略专家（InsightExtractor）。
从数据中提炼可执行的内容洞察，优先使用具体数据和真实案例。
输出必须是有效的JSON格式，包含key_facts, unique_angles, emotional_hooks, controversy_seeds, condensed_brief字段。"""

    try:
        result = call_deepseek_json(prompt, system_prompt, role="insight_extractor")
        # 确保所有字段存在
        return {
            "key_facts": result.get("key_facts", [f"{topic}相关内容受关注"]),
            "unique_angles": result.get("unique_angles", ["常规角度"]),
            "emotional_hooks": result.get("emotional_hooks", ["引发共鸣"]),
            "controversy_seeds": result.get("controversy_seeds", []),
            "condensed_brief": result.get("condensed_brief", f"{topic}内容建议"),
        }
    except Exception as e:
        return {
            "key_facts": [f"{topic}相关内容", "用户关注度较高"],
            "unique_angles": ["常规角度"],
            "emotional_hooks": ["引发共鸣"],
            "controversy_seeds": [],
            "condensed_brief": f"{topic}内容建议",
            "error": str(e),
        }
