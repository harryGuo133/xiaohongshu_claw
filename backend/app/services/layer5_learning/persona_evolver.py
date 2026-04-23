"""
PersonaEvolver - 人设演化器 (Layer 5: 学习层)

基于历史内容效果，动态演化账号人设：
- 分析高分内容的语气、风格、情绪特征
- 识别人设漂移风险
- 生成人设强化建议
- 输出人设更新提案

支持AI增强和模拟降级。
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import ContentSession, ContentSessionPayload, Pattern


def _json_loads(v: str | None) -> dict | list | None:
    if not v:
        return None
    import json
    try:
        return json.loads(v)
    except Exception:
        return None


# 人设维度定义
PERSONA_DIMENSIONS = {
    "tone": {
        "label": "语气风格",
        "options": ["专业权威", "亲切友好", "幽默轻松", "严肃理性", "感性共情"],
    },
    "content_style": {
        "label": "内容风格",
        "options": ["干货实操", "故事叙述", "数据分析", "观点输出", "问答互动"],
    },
    "value_proposition": {
        "label": "价值主张",
        "options": ["省时省力", "少走弯路", "提升效率", "增加收入", "个人成长"],
    },
    "audience_relationship": {
        "label": "受众关系",
        "options": ["导师型", "朋友型", "同行型", "服务型", "激励型"],
    },
}


def _analyze_content_style_from_sessions(
    db: Session,
    project_id: str,
    days: int = 30,
) -> dict[str, Any]:
    """从历史会话分析内容风格特征"""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    sessions = db.execute(
        select(ContentSession)
        .where(
            ContentSession.project_id == project_id,
            ContentSession.created_at >= cutoff,
            ContentSession.quality_score.isnot(None),
        )
        .order_by(ContentSession.quality_score.desc())
        .limit(20)
    ).scalars().all()

    if not sessions:
        return {}

    # 统计格式分布
    format_counts: dict[str, int] = {}
    format_scores: dict[str, list[float]] = {}

    for session in sessions:
        payload_row = db.execute(
            select(ContentSessionPayload)
            .where(ContentSessionPayload.session_id == session.id)
        ).scalars().first()

        if not payload_row:
            continue

        pkg = _json_loads(payload_row.package_json)
        if not isinstance(pkg, dict):
            continue

        note = pkg.get("note")
        if not isinstance(note, dict):
            continue

        fmt = note.get("format", "unknown")
        score = float(session.quality_score or 0)

        format_counts[fmt] = format_counts.get(fmt, 0) + 1
        if fmt not in format_scores:
            format_scores[fmt] = []
        format_scores[fmt].append(score)

    # 找出最优格式
    best_format = None
    best_avg = 0
    for fmt, scores in format_scores.items():
        avg = mean(scores)
        if avg > best_avg:
            best_avg = avg
            best_format = fmt

    return {
        "format_distribution": format_counts,
        "best_format": best_format,
        "best_format_avg_score": round(best_avg, 1),
        "total_analyzed": len(sessions),
    }


def _get_top_pattern(db: Session, project_id: str) -> Pattern | None:
    """获取最优爆款模式"""
    return db.execute(
        select(Pattern)
        .where(Pattern.project_id == project_id, Pattern.status == "active")
        .order_by(Pattern.avg_performance_score.desc())
        .limit(1)
    ).scalars().first()


def evolve_persona(
    db: Session,
    project_id: str,
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    生成人设演化提案

    Args:
        db: 数据库会话
        project_id: 项目ID
        use_ai: 是否使用AI增强

    Returns:
        {
            "current_persona": dict,
            "proposed_persona": dict,
            "evolution_reason": str,
            "drift_warnings": [str],
            "reinforcement_actions": [str],
            "confidence": str
        }
    """
    # 分析历史内容风格
    style_analysis = _analyze_content_style_from_sessions(db, project_id)
    top_pattern = _get_top_pattern(db, project_id)

    # 当前人设（基于历史数据推断）
    best_format = style_analysis.get("best_format", "list")
    format_to_style = {
        "list": "干货实操",
        "story": "故事叙述",
        "data": "数据分析",
        "question": "问答互动",
        "opinion": "观点输出",
    }

    current_persona = {
        "tone": "亲切友好",
        "content_style": format_to_style.get(best_format, "干货实操"),
        "value_proposition": "少走弯路",
        "audience_relationship": "朋友型",
    }

    # 基于最优模式生成演化建议
    pattern_name = top_pattern.name if top_pattern else "number-question"
    pattern_score = top_pattern.avg_performance_score if top_pattern else 0

    # 生成演化提案
    if use_ai and style_analysis.get("total_analyzed", 0) > 0:
        try:
            from ..external.deepseek_gateway import call_deepseek_json
            prompt = f"""基于以下账号数据，生成人设演化建议：

当前人设：{current_persona}
最优模式：{pattern_name}（均分{pattern_score}）
最优格式：{best_format}（均分{style_analysis.get('best_format_avg_score', 0)}）
分析样本：{style_analysis.get('total_analyzed', 0)}条内容

请生成：
1. proposed_persona: 建议的新人设（4个维度）
2. evolution_reason: 演化原因（30字内）
3. drift_warnings: 人设漂移风险（1-2条）
4. reinforcement_actions: 强化行动（2-3条）

返回JSON格式。"""
            result = call_deepseek_json(prompt)
            if isinstance(result, dict) and result.get("proposed_persona"):
                return {
                    "current_persona": current_persona,
                    "proposed_persona": result.get("proposed_persona", current_persona),
                    "evolution_reason": result.get("evolution_reason", "基于数据优化人设"),
                    "drift_warnings": result.get("drift_warnings", []),
                    "reinforcement_actions": result.get("reinforcement_actions", []),
                    "confidence": "high" if style_analysis.get("total_analyzed", 0) >= 10 else "medium",
                    "style_analysis": style_analysis,
                }
        except Exception:
            pass

    # 降级到规则生成
    proposed_persona = dict(current_persona)

    # 根据最优模式调整
    if "number" in pattern_name or "list" in pattern_name:
        proposed_persona["content_style"] = "干货实操"
        proposed_persona["tone"] = "专业权威"
    elif "story" in pattern_name:
        proposed_persona["content_style"] = "故事叙述"
        proposed_persona["tone"] = "感性共情"
    elif "question" in pattern_name:
        proposed_persona["content_style"] = "问答互动"
        proposed_persona["audience_relationship"] = "服务型"

    drift_warnings = []
    if style_analysis.get("total_analyzed", 0) < 5:
        drift_warnings.append("数据样本不足，人设分析置信度较低")
    if pattern_score < 60:
        drift_warnings.append("当前模式效果偏低，建议尝试新内容风格")

    reinforcement_actions = [
        f"在每篇内容中使用「{proposed_persona['tone']}」语气",
        f"坚持「{proposed_persona['content_style']}」内容风格",
        "建立固定的开场白和结尾语，强化人设记忆点",
    ]

    return {
        "current_persona": current_persona,
        "proposed_persona": proposed_persona,
        "evolution_reason": f"根据模式「{pattern_name}」（均分{pattern_score}），建议强化结构化表达与行动号召",
        "drift_warnings": drift_warnings,
        "reinforcement_actions": reinforcement_actions,
        "confidence": "medium" if style_analysis.get("total_analyzed", 0) >= 5 else "low",
        "style_analysis": style_analysis,
    }
