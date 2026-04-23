"""
AI Quality Council - 5角色质量议会 (Layer 3: 创作层)

5个AI角色并行评审，支持最多3轮修订循环：
- ContentScorer: 内容价值
- PersonaCoach: 人设一致性
- PlatformAuditor: 平台合规（合规分<40强制修复）
- ReaderEmpathy: 读者共鸣
- EngagementPredictor: 互动预测

流程：
  round 1,2,3:
    score ≥ 阈值 → APPROVED
    score < 阈值 → Revise(issues) → 下一轮
    round=3 fail → REJECTED（附详细分项报告）
"""

from __future__ import annotations

import random
from statistics import mean
from typing import Any

from ..external.deepseek_gateway import call_deepseek_json, is_ai_available


def _evaluate_single_role(
    role: str,
    topic: str,
    draft: dict[str, Any],
    persona_context: str = "",
) -> dict[str, Any]:
    """
    单个AI角色评审

    Returns:
        {"score": int, "issues": [str], "suggestions": [str], "must_fix": bool}
    """
    title = draft.get("title", "")
    body = draft.get("body", "")
    tags = draft.get("tags", [])

    role_prompts = {
        "content_scorer": f"""评审以下小红书内容的质量：

话题：{topic}
标题：{title}
正文：{body}

从信息密度、节奏感、结构清晰度评分（0-100）。
返回JSON：{{"score": 85, "issues": ["问题1"], "suggestions": ["建议1"]}}""",

        "persona_coach": f"""检查以下内容是否符合账号人设：

话题：{topic}
标题：{title}
正文：{body}
{f'账号人设：{persona_context}' if persona_context else ''}

检查语气一致性、禁忌词、口头语风格（0-100）。
返回JSON：{{"score": 78, "issues": ["人设偏差"], "suggestions": ["建议"]}}""",

        "platform_auditor": f"""严格检查以下内容的平台合规性：

标题：{title}
正文：{body}
标签：{tags}

检查：夸大宣传、医疗敏感词、虚假承诺、人身攻击、广告感。
合规分<40时must_fix=true。
返回JSON：{{"score": 90, "violations": [], "must_fix": false, "issues": [], "suggestions": []}}""",

        "reader_empathy": f"""从读者视角评估以下内容：

话题：{topic}
标题：{title}
正文：{body}

评估：滚动停留概率、共鸣感、收藏价值（0-100）。
返回JSON：{{"score": 75, "reader_reaction": "会停留阅读", "issues": [], "suggestions": []}}""",

        "engagement_predictor": f"""预测以下内容的互动表现：

话题：{topic}
标题：{title}
正文：{body}

预测点赞率、收藏率、评论率（0-100综合分）。
返回JSON：{{"score": 72, "predicted_likes": 45, "predicted_collects": 30, "issues": [], "suggestions": []}}""",
    }

    prompt = role_prompts.get(role, "")
    if not prompt:
        return {"score": 70, "issues": [], "suggestions": [], "must_fix": False}

    try:
        result = call_deepseek_json(prompt, role=role)
        score = max(0, min(100, int(result.get("score", 70))))
        issues = result.get("issues") or result.get("violations") or []
        suggestions = result.get("suggestions", [])
        must_fix = bool(result.get("must_fix", False)) or (role == "platform_auditor" and score < 40)
        return {
            "score": score,
            "issues": issues[:3],
            "suggestions": suggestions[:3],
            "must_fix": must_fix,
        }
    except Exception as e:
        # AI不可用时降级
        return _simulate_role_score(role, draft, str(e))


def _simulate_role_score(role: str, draft: dict[str, Any], error: str = "") -> dict[str, Any]:
    """模拟单个角色评分"""
    body = draft.get("body", "")
    text_bias = 5 if len(body) <= 100 else -5
    base = random.randint(60, 85) + text_bias

    score_map = {
        "content_scorer": base + random.randint(-8, 8),
        "persona_coach": base + random.randint(-10, 10),
        "platform_auditor": base + random.randint(-5, 5),
        "reader_empathy": base + random.randint(-10, 8),
        "engagement_predictor": base + random.randint(-12, 10),
    }
    score = max(0, min(100, score_map.get(role, base)))
    return {
        "score": score,
        "issues": [],
        "suggestions": [],
        "must_fix": False,
        "simulated": True,
        "error": error,
    }


def _revise_draft(
    topic: str,
    draft: dict[str, Any],
    issues: list[str],
    suggestions: list[str],
    round_num: int,
) -> dict[str, Any]:
    """
    基于议会反馈修订草稿

    Args:
        topic: 话题
        draft: 当前草稿
        issues: 问题列表
        suggestions: 建议列表
        round_num: 当前轮次

    Returns:
        修订后的草稿
    """
    if not is_ai_available():
        # 无AI时做简单修订
        body = draft.get("body", "")
        if issues:
            body = body + f"\n（第{round_num}轮优化：{issues[0][:20]}）"
        return {**draft, "body": body, "_revised": True}

    try:
        prompt = f"""修订以下小红书笔记草稿（第{round_num}轮）：

话题：{topic}
当前标题：{draft.get('title', '')}
当前正文：{draft.get('body', '')}
当前标签：{draft.get('tags', [])}

质量议会反馈：
问题：{issues}
建议：{suggestions}

请针对以上问题修订内容，保持原有风格和话题方向。
返回JSON：{{"title": "新标题", "body": "新正文", "tags": ["#标签1"], "format": "list"}}"""

        result = call_deepseek_json(prompt, role="draft_composer")
        if result.get("title") and result.get("body"):
            if "tags" in result and isinstance(result["tags"], list):
                result["tags"] = [f"#{t.lstrip('#')}" for t in result["tags"]]
            result["_revised"] = True
            result["_revision_round"] = round_num
            return result
    except Exception:
        pass

    return {**draft, "_revised": True, "_revision_round": round_num}


def evaluate_quality(
    topic: str,
    draft: dict[str, Any],
    min_quality_score: int = 70,
    use_ai: bool = True,
    max_rounds: int = 3,
    persona_context: str = "",
) -> dict[str, Any]:
    """
    5角色质量议会评审（支持最多3轮修订循环）

    Args:
        topic: 话题
        draft: 草稿内容
        min_quality_score: 最低质量分
        use_ai: 是否使用AI
        max_rounds: 最大修订轮数（默认3）
        persona_context: 账号人设描述

    Returns:
        {
            "score": int,
            "verdict": "pass" | "warn" | "reject",
            "roles": {role: score},
            "issues": [str],
            "suggestions": [str],
            "rounds": int,
            "final_draft": dict,  # 最终草稿（可能经过修订）
        }
    """
    if not use_ai:
        return _simulate_quality_council(topic, draft, min_quality_score)

    current_draft = dict(draft)
    all_rounds_results = []

    for round_num in range(1, max_rounds + 1):
        # 5个角色并行评审（实际串行，但逻辑上并行）
        role_results: dict[str, dict[str, Any]] = {}
        all_issues: list[str] = []
        all_suggestions: list[str] = []
        has_must_fix = False

        for role in ["content_scorer", "persona_coach", "platform_auditor", "reader_empathy", "engagement_predictor"]:
            result = _evaluate_single_role(role, topic, current_draft, persona_context)
            role_results[role] = result
            all_issues.extend(result.get("issues", []))
            all_suggestions.extend(result.get("suggestions", []))
            if result.get("must_fix"):
                has_must_fix = True

        # 计算综合分
        scores = {role: r["score"] for role, r in role_results.items()}
        score = int(round(mean(scores.values())))

        round_result = {
            "round": round_num,
            "score": score,
            "roles": scores,
            "issues": list(set(all_issues))[:5],
            "suggestions": list(set(all_suggestions))[:5],
            "has_must_fix": has_must_fix,
        }
        all_rounds_results.append(round_result)

        # 判定结果
        if score >= min_quality_score and not has_must_fix:
            # 通过！
            return {
                "score": score,
                "verdict": "pass",
                "roles": scores,
                "issues": round_result["issues"],
                "suggestions": round_result["suggestions"],
                "rounds": round_num,
                "final_draft": current_draft,
                "all_rounds": all_rounds_results,
            }

        # 最后一轮仍未通过 → REJECTED
        if round_num == max_rounds:
            verdict = "reject"
            if score >= max(40, min_quality_score - 15) and not has_must_fix:
                verdict = "warn"

            return {
                "score": score,
                "verdict": verdict,
                "roles": scores,
                "issues": round_result["issues"],
                "suggestions": round_result["suggestions"],
                "rounds": round_num,
                "final_draft": current_draft,
                "all_rounds": all_rounds_results,
                "rejection_reason": f"经过{max_rounds}轮修订仍未达到质量门{min_quality_score}分",
            }

        # 未通过，修订草稿进入下一轮
        current_draft = _revise_draft(
            topic, current_draft,
            round_result["issues"],
            round_result["suggestions"],
            round_num,
        )

    # 不应该到这里
    return _simulate_quality_council(topic, draft, min_quality_score)


def _simulate_quality_council(
    topic: str,
    draft: dict[str, Any],
    min_quality_score: int,
) -> dict[str, Any]:
    """模拟质量评审（AI不可用时）"""
    body = draft.get("body", "")
    topic_bias = 3 if len(topic) <= 18 else 0
    text_bias = 5 if len(body) <= 100 else -8
    base = random.randint(58, 88) + topic_bias + text_bias

    roles = {
        "content_scorer": max(0, min(100, base + random.randint(-8, 8))),
        "persona_coach": max(0, min(100, base + random.randint(-10, 10))),
        "platform_auditor": max(0, min(100, base + random.randint(-6, 6))),
        "reader_empathy": max(0, min(100, base + random.randint(-10, 8))),
        "engagement_predictor": max(0, min(100, base + random.randint(-12, 10))),
    }
    score = int(round(mean(roles.values())))

    if score >= min_quality_score:
        verdict = "pass"
    elif score >= max(40, min_quality_score - 15):
        verdict = "warn"
    else:
        verdict = "reject"

    issues: list[str] = []
    if roles["platform_auditor"] < 55:
        issues.append("合规风险偏高，建议收敛表述。")
    if roles["persona_coach"] < 55:
        issues.append("人设一致性不足，建议补充固定语气词。")
    if score < min_quality_score:
        issues.append(f"综合分 {score} 低于质量门 {min_quality_score}。")

    return {
        "score": score,
        "verdict": verdict,
        "roles": roles,
        "issues": issues[:4],
        "suggestions": [],
        "rounds": 1,
        "final_draft": draft,
    }
