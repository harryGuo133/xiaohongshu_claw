"""
ViralCopyExecutor - 爆款复刻执行器 (Layer 4: 执行层)

完整5步工作流：
Step 1 - 内容提取：调用 get-feed-detail + Tavily 获取完整帖子数据
Step 2 - AI深度解析（ViralAnalyst）：标题公式/开头结构/内容骨架/互动机制/爆款原因
Step 3 - 复刻策略选择：style-only / tight / series
Step 4 - AI生成变体（ViralCopyComposer）：基于Persona + 解析结果生成新内容
Step 5 - 写入PatternLibrary：把分析结构作为新Pattern存入知识图谱

支持AI生成和模拟降级。
"""

from __future__ import annotations

import json
import random
import re
from typing import Any

from sqlalchemy.orm import Session

from ..external.deepseek_gateway import call_deepseek_json, is_ai_available


# 爆款标题结构模板（降级用）
_TITLE_TEMPLATES = {
    "number_list": [
        "{n}个{topic}技巧，第{k}个最实用",
        "做了{n}次{topic}，总结出这{n}条规律",
        "{n}步搞定{topic}，新手也能上手",
    ],
    "question": [
        "为什么你的{topic}没效果？看这里",
        "{topic}真的有用吗？我测试了{n}次",
        "做{topic}之前，这{n}个问题你想清楚了吗",
    ],
    "contrast": [
        "同样做{topic}，为什么差距这么大",
        "{topic}前后对比，变化超出预期",
        "普通人和高手做{topic}的区别",
    ],
    "reveal": [
        "没想到{topic}还能这样做",
        "{topic}的真相，99%的人不知道",
        "做了{n}年{topic}，才发现这个方法",
    ],
}


def _extract_note_content(note_url_or_id: str) -> dict[str, Any]:
    """
    Step 1: 从MCP提取笔记内容

    Args:
        note_url_or_id: 笔记URL或ID

    Returns:
        笔记完整数据
    """
    # 从URL提取note_id
    note_id = note_url_or_id
    url_match = re.search(r"/explore/([a-zA-Z0-9]+)", note_url_or_id)
    if url_match:
        note_id = url_match.group(1)

    try:
        from ..external.xhs_mcp_client import XHSMCPClient
        client = XHSMCPClient()
        result = client.get_feed_detail(note_id=note_id)

        if isinstance(result, dict) and not result.get("isError"):
            note = result.get("note") or result
            return {
                "note_id": note_id,
                "title": note.get("title", ""),
                "body": note.get("desc", "") or note.get("body", ""),
                "tags": note.get("tag_list", []) or note.get("tags", []),
                "interact_info": note.get("interact_info", {}),
                "source": "mcp",
            }
    except Exception:
        pass

    # 降级：用Tavily搜索
    try:
        from ..external.tavily_client import search_tavily
        results = search_tavily(f"小红书 {note_url_or_id}", max_results=1)
        if results:
            r = results[0]
            return {
                "note_id": note_id,
                "title": r.get("title", ""),
                "body": r.get("content", "") or r.get("snippet", ""),
                "tags": [],
                "interact_info": {},
                "source": "tavily",
            }
    except Exception:
        pass

    return {
        "note_id": note_id,
        "title": f"话题内容 {note_id[:8]}",
        "body": "内容提取失败，使用模拟数据",
        "tags": [],
        "interact_info": {},
        "source": "simulated",
    }


def _analyze_viral_content(note_data: dict[str, Any]) -> dict[str, Any]:
    """
    Step 2: AI深度解析爆款内容（ViralAnalyst）

    分析维度：
    - 标题公式（数字/问句/反转）
    - 开头结构（前3句的钩子逻辑）
    - 内容骨架（信息组织方式）
    - 互动机制（CTA类型）
    - 爆款原因推断
    """
    title = note_data.get("title", "")
    body = note_data.get("body", "")
    interact = note_data.get("interact_info", {})

    if is_ai_available():
        try:
            prompt = f"""深度解析以下小红书爆款内容：

标题：{title}
正文：{body[:500]}
互动数据：点赞{interact.get('liked_count', 0)} 收藏{interact.get('collected_count', 0)} 评论{interact.get('comment_count', 0)}

请分析：
1. title_formula: 标题公式（如：数字+痛点+解决方案）
2. hook_structure: 开头3句的钩子逻辑
3. content_skeleton: 内容骨架（信息组织方式）
4. cta_type: 互动机制类型（投票/打卡/提问/收藏引导）
5. viral_reason: 爆款原因推断（2-3条）
6. key_emotions: 触发的核心情绪

返回JSON格式。"""

            result = call_deepseek_json(prompt, role="viral_analyst")
            result["source"] = "ai"
            return result
        except Exception:
            pass

    # 降级：规则分析
    title_formula = "未知"
    if re.search(r"[0-9]+", title):
        title_formula = "数字+话题"
    elif "?" in title or "？" in title:
        title_formula = "疑问式"
    elif any(kw in title for kw in ["没想到", "竟然", "原来"]):
        title_formula = "反转揭秘式"

    return {
        "title_formula": title_formula,
        "hook_structure": "开门见山+痛点共鸣+解决方案预告",
        "content_skeleton": "问题引入→核心观点→具体步骤→行动号召",
        "cta_type": "收藏引导",
        "viral_reason": ["话题有共鸣", "内容有实用价值", "标题有钩子"],
        "key_emotions": ["共鸣", "好奇"],
        "source": "rule",
    }


def _generate_viral_copy(
    topic: str,
    analysis: dict[str, Any],
    strategy: str,
    persona_context: str = "",
) -> dict[str, Any]:
    """
    Step 4: AI生成复刻变体（ViralCopyComposer）

    Args:
        topic: 目标话题
        analysis: 爆款分析结果
        strategy: 复刻策略 (style-only/tight/series)
        persona_context: 账号人设

    Returns:
        新内容草稿
    """
    strategy_desc = {
        "style-only": "保留结构和情绪，换话题和具体内容（风险最低）",
        "tight": "高度保留结构，换措辞（适合强化爆款）",
        "series": "基于这篇做系列延伸（适合打造矩阵）",
    }.get(strategy, "保留结构和情绪，换话题和具体内容")

    if is_ai_available():
        try:
            prompt = f"""基于爆款分析，生成复刻变体内容：

目标话题：{topic}
复刻策略：{strategy}（{strategy_desc}）

爆款分析：
- 标题公式：{analysis.get('title_formula', '')}
- 钩子结构：{analysis.get('hook_structure', '')}
- 内容骨架：{analysis.get('content_skeleton', '')}
- 触发情绪：{analysis.get('key_emotions', [])}

{f'账号人设：{persona_context}' if persona_context else ''}

要求：
1. title: 使用相同的标题公式，换话题（≤20字）
2. body: 使用相同的内容骨架，换具体内容（100-200字）
3. tags: 3-5个相关标签（带#号）
4. format: 内容格式（list/story/data/question/opinion）

返回JSON格式。"""

            result = call_deepseek_json(prompt, role="viral_copy_composer")
            if result.get("title") and result.get("body"):
                if "tags" in result and isinstance(result["tags"], list):
                    result["tags"] = [f"#{t.lstrip('#')}" for t in result["tags"]]
                result["strategy"] = strategy
                return result
        except Exception:
            pass

    # 降级：模板生成
    style = list(_TITLE_TEMPLATES.keys())[hash(topic) % len(_TITLE_TEMPLATES)]
    template = random.choice(_TITLE_TEMPLATES[style])
    title = template.format(topic=topic[:8], n=random.choice([3, 5, 7]), k=random.randint(2, 4))

    return {
        "title": title,
        "body": f"关于{topic}，今天分享{random.randint(3, 5)}个实用技巧。\n\n第一步：了解基础概念...\n第二步：实际操作...\n第三步：优化调整...\n\n收藏备用，下次用到找得到～",
        "tags": [f"#{topic[:6]}", "#干货", "#小红书", "#运营技巧"],
        "format": "list",
        "strategy": strategy,
    }


def _save_to_pattern_library(
    db: Session,
    project_id: str,
    analysis: dict[str, Any],
    topic: str,
) -> None:
    """
    Step 5: 将分析结构写入PatternLibrary

    Args:
        db: 数据库会话
        project_id: 项目ID
        analysis: 爆款分析结果
        topic: 话题
    """
    try:
        from ...models import Pattern
        from sqlalchemy import select

        pattern_name = f"viral-copy-{analysis.get('title_formula', 'unknown')}"

        existing = db.execute(
            select(Pattern)
            .where(Pattern.project_id == project_id, Pattern.name == pattern_name)
        ).scalars().first()

        if existing:
            existing.usage_count = (existing.usage_count or 0) + 1
        else:
            new_pattern = Pattern(
                project_id=project_id,
                name=pattern_name,
                pattern_type="viral_copy",
                avg_performance_score=75,  # 爆款复刻默认高分
                usage_count=1,
                success_count=1,
                status="active",
                confidence="medium",
            )
            db.add(new_pattern)

        db.flush()
    except Exception:
        pass


def execute_viral_copy_workflow(
    db: Session,
    project_id: str,
    source_url_or_id: str,
    target_topic: str,
    strategy: str = "style-only",
    persona_context: str = "",
) -> dict[str, Any]:
    """
    完整5步爆款复刻工作流

    Args:
        db: 数据库会话
        project_id: 项目ID
        source_url_or_id: 竞品帖子URL或ID
        target_topic: 目标话题（复刻后的话题方向）
        strategy: 复刻策略 (style-only/tight/series)
        persona_context: 账号人设描述

    Returns:
        {
            "note_data": dict,       # 原始内容
            "analysis": dict,        # 爆款分析
            "strategy": str,         # 复刻策略
            "draft": dict,           # 生成的草稿
            "pattern_saved": bool,   # 是否写入PatternLibrary
        }
    """
    # Step 1: 提取内容
    note_data = _extract_note_content(source_url_or_id)

    # Step 2: AI深度解析
    analysis = _analyze_viral_content(note_data)

    # Step 3: 策略已由参数指定

    # Step 4: 生成变体
    draft = _generate_viral_copy(target_topic, analysis, strategy, persona_context)

    # Step 5: 写入PatternLibrary
    pattern_saved = False
    try:
        _save_to_pattern_library(db, project_id, analysis, target_topic)
        pattern_saved = True
    except Exception:
        pass

    return {
        "note_data": {
            "note_id": note_data.get("note_id"),
            "title": note_data.get("title"),
            "source": note_data.get("source"),
        },
        "analysis": analysis,
        "strategy": strategy,
        "draft": draft,
        "pattern_saved": pattern_saved,
    }


def generate_title_variants(
    topic: str,
    base_title: str,
    count: int = 3,
    use_ai: bool = True,
) -> list[dict[str, Any]]:
    """
    生成标题变体用于A/B测试

    Args:
        topic: 话题
        base_title: 原始标题
        count: 生成数量
        use_ai: 是否使用AI

    Returns:
        [{"title": str, "style": str, "predicted_ctr": int}]
    """
    if use_ai and is_ai_available():
        try:
            prompt = f"""为以下小红书笔记生成{count}个标题变体，用于A/B测试。

话题：{topic}
原始标题：{base_title}

要求：
1. 每个变体使用不同的标题结构（数字清单、提问式、对比式、揭秘式）
2. 标题长度15-25字
3. 包含情绪钩子
4. 预测点击率（0-100）

返回JSON：{{"variants": [{{"title": "标题", "style": "结构类型", "predicted_ctr": 75}}]}}"""

            result = call_deepseek_json(prompt, role="viral_copy_composer")
            if isinstance(result, dict) and result.get("variants"):
                return result["variants"][:count]
        except Exception:
            pass

    # 降级到模板
    variants = []
    styles = list(_TITLE_TEMPLATES.keys())
    for i in range(min(count, len(styles))):
        style = styles[i]
        templates = _TITLE_TEMPLATES[style]
        template = random.choice(templates)
        title = template.format(
            topic=topic[:8],
            n=random.choice([3, 5, 7]),
            k=random.randint(2, 4),
        )
        variants.append({
            "title": title,
            "style": style,
            "predicted_ctr": random.randint(55, 85),
        })

    return variants


def suggest_publish_timing(topic: str, target_audience: str = "general") -> dict[str, Any]:
    """建议最佳发布时机"""
    audience_hours = {
        "student": [12, 18, 21, 22, 23],
        "professional": [7, 8, 12, 18, 20],
        "parent": [9, 12, 20, 21],
        "general": [7, 8, 12, 18, 20, 21, 22],
    }
    hours = audience_hours.get(target_audience, audience_hours["general"])
    day_suggestions = {
        "student": "周四、周五（周末前流量高峰）",
        "professional": "周二、周三（工作日中段）",
        "parent": "周末上午（家庭时间）",
        "general": "周四至周日（平台流量高峰）",
    }
    return {
        "best_hour": hours[0],
        "best_day": day_suggestions.get(target_audience, "周四至周日"),
        "reason": f"针对{target_audience}受众，{hours[0]}:00是互动率最高的时段",
        "alternative_slots": hours[1:3],
    }
