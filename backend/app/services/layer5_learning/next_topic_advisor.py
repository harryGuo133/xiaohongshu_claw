"""
NextTopicAdvisor - 下期选题顾问 (Layer 5: 学习层)

基于历史数据、感知快照、模式库，智能推荐下期话题：
- 分析历史高分话题
- 结合当前趋势数据
- 考虑话题冷却期
- 生成优先级队列（immediate/plan/pause）

支持AI增强和模拟降级。
"""

from __future__ import annotations

from datetime import datetime, timezone
from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import Pattern, PerceptionSnapshot, TopicRecord


def _json_loads(v: str | None) -> dict | list | None:
    if not v:
        return None
    import json
    try:
        return json.loads(v)
    except Exception:
        return None


def _get_trending_topics_from_snapshots(
    db: Session,
    project_id: str,
    limit: int = 10,
) -> list[str]:
    """从最近的感知快照中提取热门话题"""
    trending = []

    # 获取最近的趋势雷达快照
    radar_snap = db.execute(
        select(PerceptionSnapshot)
        .where(
            PerceptionSnapshot.project_id == project_id,
            PerceptionSnapshot.kind == "trend_radar",
        )
        .order_by(PerceptionSnapshot.created_at.desc())
        .limit(1)
    ).scalars().first()

    if radar_snap:
        output = _json_loads(radar_snap.output_json)
        if isinstance(output, dict):
            for item in (output.get("hot_now") or [])[:3]:
                if isinstance(item, dict) and item.get("topic"):
                    trending.append(str(item["topic"]))
            for item in (output.get("rising") or [])[:2]:
                if isinstance(item, dict) and item.get("topic"):
                    trending.append(str(item["topic"]))

    # 获取最近的搜索探针快照
    probe_snap = db.execute(
        select(PerceptionSnapshot)
        .where(
            PerceptionSnapshot.project_id == project_id,
            PerceptionSnapshot.kind == "search_probe",
        )
        .order_by(PerceptionSnapshot.created_at.desc())
        .limit(1)
    ).scalars().first()

    if probe_snap:
        output = _json_loads(probe_snap.output_json)
        if isinstance(output, dict):
            for angle in (output.get("uncovered_angles") or [])[:2]:
                if isinstance(angle, str) and angle:
                    trending.append(angle)

    return trending[:limit]


def _get_best_patterns(db: Session, project_id: str) -> list[dict[str, Any]]:
    """获取最优爆款模式"""
    patterns = db.execute(
        select(Pattern)
        .where(
            Pattern.project_id == project_id,
            Pattern.status == "active",
        )
        .order_by(Pattern.avg_performance_score.desc())
        .limit(3)
    ).scalars().all()

    return [
        {
            "name": p.name,
            "avg_score": p.avg_performance_score,
            "confidence": p.confidence,
        }
        for p in patterns
    ]


def advise_next_topics(
    db: Session,
    project_id: str,
    limit: int = 6,
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    生成下期选题推荐

    Args:
        db: 数据库会话
        project_id: 项目ID
        limit: 推荐数量
        use_ai: 是否使用AI增强

    Returns:
        {
            "immediate": [{"topic": str, "reason": str, "urgency": str, "score": int}],
            "plan": [{"topic": str, "reason": str, "best_window": str, "score": int}],
            "pause": [{"topic": str, "reason": str}],
            "advisor_insights": str,
            "best_patterns": [dict],
            "trending_topics": [str]
        }
    """
    now = datetime.now(timezone.utc)

    # 获取历史话题记录
    topic_records = db.execute(
        select(TopicRecord)
        .where(TopicRecord.project_id == project_id)
        .order_by(TopicRecord.avg_performance_score.desc(), TopicRecord.updated_at.desc())
        .limit(30)
    ).scalars().all()

    # 获取趋势话题
    trending_topics = _get_trending_topics_from_snapshots(db, project_id)

    # 获取最优模式
    best_patterns = _get_best_patterns(db, project_id)

    # 分类话题
    immediate: list[dict[str, Any]] = []
    plan: list[dict[str, Any]] = []
    pause: list[dict[str, Any]] = []

    for record in topic_records[:limit * 2]:
        # 检查冷却期
        avoid_until = record.should_avoid_until
        if avoid_until:
            # 统一时区处理
            if avoid_until.tzinfo is None:
                from datetime import timezone as tz
                avoid_until = avoid_until.replace(tzinfo=tz.utc)
            if avoid_until > now:
                pause.append({
                    "topic": record.topic_text,
                    "reason": f"冷却期中，{avoid_until.strftime('%m/%d')}后可用",
                })
                continue
            pause.append({
                "topic": record.topic_text,
                "reason": f"冷却期中，{record.should_avoid_until.strftime('%m/%d')}后可用",
            })
            continue

        score = record.avg_performance_score or 0
        usage = record.usage_count or 0

        if score >= 75:
            # 高分话题 → 立即执行
            urgency = "24h内发" if score >= 85 else "48h内发"
            immediate.append({
                "topic": record.topic_text,
                "reason": f"历史均分{score}，表现优秀",
                "urgency": urgency,
                "score": score,
                "usage_count": usage,
            })
        elif score >= 55:
            # 中等话题 → 计划执行
            plan.append({
                "topic": record.topic_text,
                "reason": f"历史均分{score}，有提升空间",
                "best_window": "本周内",
                "score": score,
                "usage_count": usage,
            })
        else:
            # 低分话题 → 暂停
            pause.append({
                "topic": record.topic_text,
                "reason": f"历史均分{score}偏低，建议暂停",
            })

    # 将趋势话题加入immediate（如果不在历史记录中）
    existing_topics = {r.topic_text for r in topic_records}
    for trend_topic in trending_topics[:3]:
        if trend_topic not in existing_topics and len(immediate) < limit:
            immediate.append({
                "topic": trend_topic,
                "reason": "当前趋势热点，建议抢先布局",
                "urgency": "24h内发",
                "score": 70,  # 趋势话题默认70分
                "usage_count": 0,
            })

    # 如果没有任何推荐，添加默认推荐
    if not immediate and not plan:
        immediate = [
            {"topic": "小红书运营避坑指南", "reason": "冷启动默认推荐", "urgency": "24h内发", "score": 70, "usage_count": 0},
            {"topic": "新手必看内容策略", "reason": "冷启动默认推荐", "urgency": "48h内发", "score": 65, "usage_count": 0},
        ]

    # AI增强洞察
    advisor_insights = _generate_advisor_insights(
        immediate, plan, pause, best_patterns, trending_topics, use_ai
    )

    return {
        "immediate": immediate[:3],
        "plan": plan[:5],
        "pause": pause[:5],
        "advisor_insights": advisor_insights,
        "best_patterns": best_patterns,
        "trending_topics": trending_topics[:5],
    }


def _generate_advisor_insights(
    immediate: list,
    plan: list,
    pause: list,
    best_patterns: list,
    trending_topics: list,
    use_ai: bool,
) -> str:
    """生成顾问洞察"""
    if use_ai and (immediate or plan):
        try:
            from ..external.deepseek_gateway import call_deepseek_json
            prompt = f"""基于以下选题数据，生成一句精炼的运营建议（50字内）：

立即执行话题：{[t['topic'] for t in immediate[:2]]}
计划话题：{[t['topic'] for t in plan[:2]]}
当前趋势：{trending_topics[:3]}
最优模式：{[p['name'] for p in best_patterns[:2]]}

返回JSON：{{"insight": "建议内容"}}"""
            result = call_deepseek_json(prompt)
            if isinstance(result, dict) and result.get("insight"):
                return str(result["insight"])
        except Exception:
            pass

    # 降级到规则生成
    parts = []
    if immediate:
        parts.append(f"优先执行「{immediate[0]['topic'][:10]}」等{len(immediate)}个高分话题")
    if trending_topics:
        parts.append(f"「{trending_topics[0][:8]}」是当前趋势热点")
    if best_patterns:
        parts.append(f"建议使用「{best_patterns[0]['name']}」模式")

    return "，".join(parts) + "。" if parts else "优先执行高热度且人设匹配的话题，低分主题先暂停。"
