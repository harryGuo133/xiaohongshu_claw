"""
PerformanceAnalyst - 效果分析师 (Layer 5: 学习层)

分析已发布内容的效果数据，提炼规律：
- 分析质量分与实际互动的相关性
- 识别高效话题和格式
- 生成效果报告

支持真实数据分析和模拟降级。
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from statistics import mean, stdev
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import ContentSession, ContentSessionPayload, Pattern, TopicRecord


def _json_loads(v: str | None) -> dict | list | None:
    if not v:
        return None
    import json
    try:
        return json.loads(v)
    except Exception:
        return None


def analyze_session_performance(
    db: Session,
    project_id: str,
    days: int = 30,
    limit: int = 50,
) -> dict[str, Any]:
    """
    分析近期会话效果

    Args:
        db: 数据库会话
        project_id: 项目ID
        days: 分析天数
        limit: 最大分析条数

    Returns:
        {
            "total_sessions": int,
            "success_rate": float,
            "avg_quality_score": float,
            "top_formats": [{"format": str, "avg_score": float, "count": int}],
            "top_topics": [{"topic": str, "avg_score": float}],
            "quality_trend": "improving" | "stable" | "declining",
            "insights": [str]
        }
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(7, min(days, 120)))

    sessions = db.execute(
        select(ContentSession)
        .where(
            ContentSession.project_id == project_id,
            ContentSession.created_at >= cutoff,
        )
        .order_by(ContentSession.created_at.desc())
        .limit(max(10, min(limit, 200)))
    ).scalars().all()

    if not sessions:
        return {
            "total_sessions": 0,
            "success_rate": 0.0,
            "avg_quality_score": 0.0,
            "top_formats": [],
            "top_topics": [],
            "quality_trend": "stable",
            "insights": ["暂无会话数据，请先运行自动驾驶任务"],
        }

    # 基础统计
    total = len(sessions)
    successful = [s for s in sessions if s.state in ("LEARNED", "PUBLISHED")]
    success_rate = len(successful) / total * 100

    quality_scores = [s.quality_score for s in sessions if s.quality_score is not None]
    avg_quality = mean(quality_scores) if quality_scores else 0.0

    # 格式分析（从payload中提取）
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
        score = session.quality_score or 0
        if fmt not in format_scores:
            format_scores[fmt] = []
        format_scores[fmt].append(float(score))

    top_formats = []
    for fmt, scores in sorted(format_scores.items(), key=lambda x: mean(x[1]), reverse=True):
        top_formats.append({
            "format": fmt,
            "avg_score": round(mean(scores), 1),
            "count": len(scores),
        })

    # 话题分析
    topic_scores: dict[str, list[float]] = {}
    for session in sessions:
        topic = session.topic[:20] if session.topic else "未知"
        score = float(session.quality_score or 0)
        if topic not in topic_scores:
            topic_scores[topic] = []
        topic_scores[topic].append(score)

    top_topics = [
        {"topic": t, "avg_score": round(mean(s), 1)}
        for t, s in sorted(topic_scores.items(), key=lambda x: mean(x[1]), reverse=True)[:5]
    ]

    # 质量趋势（比较前半段和后半段）
    quality_trend = "stable"
    if len(quality_scores) >= 6:
        mid = len(quality_scores) // 2
        recent_avg = mean(quality_scores[:mid])
        older_avg = mean(quality_scores[mid:])
        if recent_avg > older_avg + 3:
            quality_trend = "improving"
        elif recent_avg < older_avg - 3:
            quality_trend = "declining"

    # 生成洞察
    insights = []
    if success_rate >= 70:
        insights.append(f"发布成功率{success_rate:.0f}%，整体表现良好")
    elif success_rate >= 50:
        insights.append(f"发布成功率{success_rate:.0f}%，有提升空间")
    else:
        insights.append(f"发布成功率仅{success_rate:.0f}%，建议检查质量门设置")

    if top_formats:
        best_fmt = top_formats[0]
        insights.append(f"「{best_fmt['format']}」格式平均质量分最高（{best_fmt['avg_score']}分）")

    if quality_trend == "improving":
        insights.append("近期内容质量呈上升趋势，继续保持")
    elif quality_trend == "declining":
        insights.append("近期内容质量有所下滑，建议回顾选题策略")

    return {
        "total_sessions": total,
        "success_rate": round(success_rate, 1),
        "avg_quality_score": round(avg_quality, 1),
        "top_formats": top_formats[:5],
        "top_topics": top_topics,
        "quality_trend": quality_trend,
        "insights": insights[:5],
    }


def generate_performance_report(
    db: Session,
    project_id: str,
    days: int = 30,
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    生成完整效果报告（含预测vs实际对比）

    原始架构要求：
    - 实际 vs 预测对比（EngagementPredictor 当时预测了多少？偏差多少？）
    - 成功归因：哪个元素最可能是高效的原因
    - 失败归因：哪个环节拖累了效果
    - performance_grade: S(>90) / A(70-90) / B(50-70) / C(30-50) / D(<30)
    """
    analysis = analyze_session_performance(db, project_id, days=days)

    # 预测vs实际对比
    prediction_vs_actual = _compare_prediction_vs_actual(db, project_id, days)
    if prediction_vs_actual:
        analysis["prediction_vs_actual"] = prediction_vs_actual

    # 效果等级
    avg_score = analysis.get("avg_quality_score", 0)
    if avg_score >= 90:
        grade = "S"
    elif avg_score >= 70:
        grade = "A"
    elif avg_score >= 50:
        grade = "B"
    elif avg_score >= 30:
        grade = "C"
    else:
        grade = "D"
    analysis["performance_grade"] = grade

    if use_ai and analysis["total_sessions"] > 0:
        try:
            from ..external.deepseek_gateway import call_deepseek_json
            prompt = f"""基于以下小红书账号运营数据，生成专业的效果分析报告。

数据摘要：
- 分析周期：近{days}天
- 总会话数：{analysis['total_sessions']}
- 发布成功率：{analysis['success_rate']}%
- 平均质量分：{analysis['avg_quality_score']}
- 效果等级：{grade}
- 质量趋势：{analysis['quality_trend']}
- 最佳格式：{analysis['top_formats'][:2] if analysis['top_formats'] else '暂无'}
- 预测偏差：{prediction_vs_actual.get('avg_deviation', 'N/A') if prediction_vs_actual else 'N/A'}

请生成：
1. core_findings: 核心发现（2-3条，含成功/失败归因）
2. improvements: 改进建议（2-3条，具体可执行）
3. next_focus: 下期重点（1-2条）
4. attribution: 成功/失败归因分析

返回JSON格式。"""
            ai_result = call_deepseek_json(prompt, role="performance_analyst")
            if isinstance(ai_result, dict):
                analysis["ai_report"] = ai_result
        except Exception:
            pass

    return analysis


def _compare_prediction_vs_actual(
    db: Session,
    project_id: str,
    days: int = 30,
) -> dict[str, Any] | None:
    """
    预测vs实际对比分析

    比较 EngagementPredictor 的预测分 vs 实际互动数据
    """
    from datetime import timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    sessions = db.execute(
        select(ContentSession)
        .where(
            ContentSession.project_id == project_id,
            ContentSession.created_at >= cutoff,
            ContentSession.metrics_json.isnot(None),
        )
        .limit(30)
    ).scalars().all()

    if not sessions:
        return None

    comparisons = []
    for session in sessions:
        metrics = _json_loads(session.metrics_json)
        if not isinstance(metrics, dict):
            continue

        # 获取预测分（从payload的quality.roles.engagement_predictor）
        payload_row = db.execute(
            select(ContentSessionPayload)
            .where(ContentSessionPayload.session_id == session.id)
        ).scalars().first()

        predicted_score = None
        if payload_row:
            quality = _json_loads(payload_row.quality_json)
            if isinstance(quality, dict):
                roles = quality.get("roles", {})
                predicted_score = roles.get("engagement_predictor")

        actual_engagement = metrics.get("engagement_score", 0)
        # 归一化实际互动分到0-100
        normalized_actual = min(100, actual_engagement // 2)

        if predicted_score is not None:
            deviation = normalized_actual - predicted_score
            comparisons.append({
                "topic": session.topic[:20],
                "predicted": predicted_score,
                "actual": normalized_actual,
                "deviation": deviation,
            })

    if not comparisons:
        return None

    avg_deviation = sum(c["deviation"] for c in comparisons) / len(comparisons)
    over_predicted = sum(1 for c in comparisons if c["deviation"] < -10)
    under_predicted = sum(1 for c in comparisons if c["deviation"] > 10)

    return {
        "sample_count": len(comparisons),
        "avg_deviation": round(avg_deviation, 1),
        "over_predicted_count": over_predicted,
        "under_predicted_count": under_predicted,
        "accuracy_note": (
            "预测偏高，实际效果不如预期" if avg_deviation < -5
            else "预测偏低，实际效果超出预期" if avg_deviation > 5
            else "预测准确度良好"
        ),
        "samples": comparisons[:5],
    }
