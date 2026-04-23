"""
CommentOrchestrator - 评论编排器 (Layer 4: 执行层)

管理笔记发布后的评论互动策略：
- 生成首条引导评论（钩子评论）
- AI分类评论（求知型/认同型/争议型/垃圾型）
- AI生成回复（按Persona语气，≤280字）
- 维护互动热度

支持真实MCP调用和模拟降级。
"""

from __future__ import annotations

import random
from typing import Any

from ..external.deepseek_gateway import call_deepseek_json, is_ai_available
from ..external.xhs_mcp_client import XHSMCPClient


# 评论策略模板
_HOOK_COMMENT_TEMPLATES = [
    "你们最想了解哪个部分？评论告诉我，我来详细说～",
    "有没有遇到同样情况的？来聊聊你的经历👇",
    "这个方法我用了{days}天，效果超出预期！你们试过吗？",
    "先收藏，下次用到的时候找得到～",
    "有问题直接问我，看到必回！",
    "关注我，持续更新这类干货内容🔥",
]

# 评论分类规则（快速规则，AI不可用时使用）
_COMMENT_TYPE_RULES = {
    "question": ["怎么", "如何", "为什么", "是什么", "哪里", "?", "？", "能不能", "可以吗"],
    "praise": ["太好了", "很有用", "学到了", "感谢", "收藏", "干货", "赞", "棒", "厉害"],
    "dispute": ["不对", "错了", "不是这样", "有问题", "不同意", "反对"],
    "spam": ["加微信", "私信", "合作", "推广", "广告", "刷单"],
}


def _classify_comment_rule(text: str) -> str:
    """规则分类评论"""
    for ctype, keywords in _COMMENT_TYPE_RULES.items():
        if any(kw in text for kw in keywords):
            return ctype
    return "general"


def generate_hook_comment(
    topic: str,
    note_content: str | None = None,
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    生成首条引导评论（钩子评论）

    Args:
        topic: 笔记话题
        note_content: 笔记内容（可选，用于AI生成更相关的评论）
        use_ai: 是否使用AI生成

    Returns:
        {
            "comment": str,
            "strategy": str,
            "expected_engagement": int
        }
    """
    if use_ai and is_ai_available():
        try:
            prompt = f"""为以下小红书笔记生成一条引导评论，目的是增加互动率。

话题：{topic}
{f'内容摘要：{note_content[:200]}' if note_content else ''}

要求：
1. 自然口语化，不超过30字
2. 引导读者互动（提问、分享经历、收藏等）
3. 符合小红书风格，不能有广告感

返回JSON：{{"comment": "评论内容", "strategy": "互动策略说明", "expected_engagement": 预期互动提升百分比}}"""

            result = call_deepseek_json(prompt, role="comment_replier")
            if isinstance(result, dict) and result.get("comment"):
                return result
        except Exception:
            pass

    # 降级到模板
    template = random.choice(_HOOK_COMMENT_TEMPLATES)
    comment = template.format(days=random.randint(3, 14))
    return {
        "comment": comment,
        "strategy": "模板引导评论",
        "expected_engagement": random.randint(15, 35),
    }


def classify_and_reply_comments(
    comments: list[dict[str, Any]],
    topic: str,
    persona_context: str = "",
    use_ai: bool = True,
    max_replies: int = 3,
) -> dict[str, Any]:
    """
    AI分类评论并生成回复

    Args:
        comments: 评论列表
        topic: 笔记话题
        persona_context: 账号人设描述
        use_ai: 是否使用AI
        max_replies: 每次最多回复数量（防风控）

    Returns:
        {
            "classified": [{"comment": str, "type": str, "priority": int}],
            "replies": [{"comment_id": str, "reply": str, "type": str}],
            "skipped": int,
            "flagged": [str]
        }
    """
    classified = []
    replies = []
    skipped = 0
    flagged = []

    for comment in comments[:20]:  # 最多处理20条
        text = str(comment.get("content") or comment.get("text") or "").strip()
        if not text:
            continue

        comment_id = str(comment.get("comment_id") or comment.get("id") or "")
        like_count = int(comment.get("like_count") or 0)

        # 分类
        if use_ai and is_ai_available():
            try:
                classify_prompt = f"""分类以下小红书评论：

评论：{text}
笔记话题：{topic}

分类选项：question(求知)/praise(认同)/dispute(争议)/spam(垃圾)/general(普通)
优先级：高价值评论(高赞/问题)=3, 普通=2, 垃圾=1

返回JSON：{{"type": "question", "priority": 3, "should_reply": true}}"""
                result = call_deepseek_json(classify_prompt, role="comment_analyst")
                comment_type = result.get("type", "general")
                priority = int(result.get("priority", 2))
                should_reply = bool(result.get("should_reply", True))
            except Exception:
                comment_type = _classify_comment_rule(text)
                priority = 3 if like_count > 10 else 2
                should_reply = comment_type != "spam"
        else:
            comment_type = _classify_comment_rule(text)
            priority = 3 if like_count > 10 else 2
            should_reply = comment_type != "spam"

        classified.append({
            "comment_id": comment_id,
            "text": text[:100],
            "type": comment_type,
            "priority": priority,
            "like_count": like_count,
        })

        if comment_type == "spam":
            flagged.append(text[:50])
            skipped += 1
            continue

    # 按优先级排序，取前max_replies条回复
    to_reply = sorted(
        [c for c in classified if c["type"] != "spam"],
        key=lambda x: x["priority"],
        reverse=True,
    )[:max_replies]

    for item in to_reply:
        reply_text = _generate_reply(
            item["text"],
            item["type"],
            topic,
            persona_context,
            use_ai,
        )
        if reply_text:
            replies.append({
                "comment_id": item["comment_id"],
                "reply": reply_text,
                "type": item["type"],
            })

    return {
        "classified": classified,
        "replies": replies,
        "skipped": skipped,
        "flagged": flagged,
    }


def _generate_reply(
    comment_text: str,
    comment_type: str,
    topic: str,
    persona_context: str,
    use_ai: bool,
) -> str | None:
    """生成单条回复"""
    if use_ai and is_ai_available():
        try:
            prompt = f"""为以下小红书评论生成回复：

评论：{comment_text}
评论类型：{comment_type}
笔记话题：{topic}
{f'账号人设：{persona_context}' if persona_context else ''}

要求：
1. 长度≤280字
2. 自然口语化，符合账号人设
3. 不能有广告感或商业推广
4. 求知型→提供信息；认同型→情感互动；争议型→理性回应

返回JSON：{{"reply": "回复内容"}}"""

            result = call_deepseek_json(prompt, role="comment_replier")
            reply = result.get("reply", "")
            if reply and len(reply) <= 280:
                return reply
        except Exception:
            pass

    # 降级到模板回复
    templates = {
        "question": ["好问题！{topic}这个确实需要注意，我来详细说一下～", "感谢提问！关于{topic}，关键是..."],
        "praise": ["谢谢你的支持！后续会继续分享{topic}相关内容～", "感谢认可！你的鼓励是我继续创作的动力🙏"],
        "dispute": ["感谢你的不同看法！{topic}确实有多种角度，你说的也有道理～", "谢谢指出！我会再深入研究一下这个问题"],
        "general": ["感谢评论！有问题随时问我～", "谢谢关注！后续会更新更多{topic}内容"],
    }
    template_list = templates.get(comment_type, templates["general"])
    template = random.choice(template_list)
    return template.format(topic=topic[:8])


def post_hook_comment(
    note_id: str,
    topic: str,
    note_content: str | None = None,
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    发布钩子评论到笔记

    Args:
        note_id: 笔记ID
        topic: 话题
        note_content: 笔记内容
        use_ai: 是否使用AI

    Returns:
        {
            "success": bool,
            "comment_id": str | None,
            "comment": str,
            "error": str | None
        }
    """
    hook = generate_hook_comment(topic, note_content, use_ai)
    comment_text = hook["comment"]

    client = XHSMCPClient()
    try:
        result = client.post_comment(note_id=note_id, content=comment_text)

        if isinstance(result, dict) and result.get("isError"):
            raise RuntimeError("MCP service error")

        return {
            "success": True,
            "comment_id": result.get("comment_id"),
            "comment": comment_text,
            "strategy": hook.get("strategy"),
        }
    except Exception as e:
        return {
            "success": False,
            "comment_id": None,
            "comment": comment_text,
            "error": str(e),
        }


def orchestrate_engagement(
    note_id: str,
    topic: str,
    strategy: str = "light",
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    编排完整的互动策略

    Args:
        note_id: 笔记ID
        topic: 话题
        strategy: 互动策略 (light=轻度, medium=中度, aggressive=积极)
        use_ai: 是否使用AI

    Returns:
        {
            "actions_planned": int,
            "hook_comment": dict,
            "engagement_plan": [str],
            "estimated_boost": int
        }
    """
    hook = generate_hook_comment(topic, use_ai=use_ai)

    plans = {
        "light": [
            "发布1条引导评论",
            "24小时后查看互动数据",
        ],
        "medium": [
            "发布1条引导评论",
            "回复前5条用户评论",
            "12小时后发布追加内容",
            "24小时后数据复盘",
        ],
        "aggressive": [
            "发布1条引导评论",
            "回复所有用户评论",
            "6小时后发布追加内容",
            "点赞高质量评论",
            "12小时后数据复盘",
            "24小时后发布相关话题",
        ],
    }

    plan = plans.get(strategy, plans["light"])

    return {
        "actions_planned": len(plan),
        "hook_comment": hook,
        "engagement_plan": plan,
        "estimated_boost": random.randint(20, 60) if strategy == "aggressive" else random.randint(10, 30),
    }
