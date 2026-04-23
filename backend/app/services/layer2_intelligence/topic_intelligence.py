"""
TopicIntelligence - 话题决策引擎 (Layer 2: 智能层)

多维度评估话题潜力，生成优先级队列：
- 热度趋势 × 0.25
- 竞争空间 × 0.25
- 人设契合度 × 0.20
- 历史同类效果 × 0.20
- 创作难度 × 0.10（难度低加分）

替换原来的 random.randint(35, 92) 潜力分。
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import ContentSession, PerceptionSnapshot, TopicRecord


def _json_loads(v: str | None) -> dict | list | None:
    if not v:
        return None
    import json
    try:
        return json.loads(v)
    except Exception:
        return None


def _score_trend_momentum(topic: str, db: Session, project_id: str) -> int:
    """
    热度趋势分（0-100）
    从最近的感知快照中评估话题热度
    """
    # 查找最近的趋势雷达快照
    snap = db.execute(
        select(PerceptionSnapshot)
        .where(
            PerceptionSnapshot.project_id == project_id,
            PerceptionSnapshot.kind == "trend_radar",
        )
        .order_by(PerceptionSnapshot.created_at.desc())
        .limit(1)
    ).scalars().first()

    if snap:
        output = _json_loads(snap.output_json)
        if isinstance(output, dict):
            # 检查是否在hot_now中
            for item in (output.get("hot_now") or []):
                if isinstance(item, dict) and topic[:6] in str(item.get("topic", "")):
                    return min(95, int(item.get("score", 70)) + 10)
            # 检查是否在rising中
            for item in (output.get("rising") or []):
                if isinstance(item, dict) and topic[:6] in str(item.get("topic", "")):
                    return int(item.get("score", 60))

    # 从搜索探针快照评估
    probe_snap = db.execute(
        select(PerceptionSnapshot)
        .where(
            PerceptionSnapshot.project_id == project_id,
            PerceptionSnapshot.kind == "search_probe",
            PerceptionSnapshot.query_text.isnot(None),
        )
        .order_by(PerceptionSnapshot.created_at.desc())
        .limit(5)
    ).scalars().all()

    for snap in probe_snap:
        if snap.query_text and topic[:4] in snap.query_text:
            output = _json_loads(snap.output_json)
            if isinstance(output, dict):
                saturation = output.get("saturation_level", "medium")
                if saturation == "low":
                    return 75  # 低饱和 = 高机会
                elif saturation == "medium":
                    return 60
                else:
                    return 40  # 高饱和 = 竞争激烈

    return 55  # 默认中等热度


def _score_competition_space(topic: str, db: Session, project_id: str) -> int:
    """
    竞争空间分（0-100）
    饱和度低 = 竞争空间大 = 高分
    """
    snap = db.execute(
        select(PerceptionSnapshot)
        .where(
            PerceptionSnapshot.project_id == project_id,
            PerceptionSnapshot.kind == "search_probe",
        )
        .order_by(PerceptionSnapshot.created_at.desc())
        .limit(3)
    ).scalars().all()

    for s in snap:
        if s.query_text and topic[:4] in s.query_text:
            output = _json_loads(s.output_json)
            if isinstance(output, dict):
                saturation = output.get("saturation_level", "medium")
                uncovered = len(output.get("uncovered_angles") or [])
                base = {"low": 80, "medium": 55, "high": 30}.get(saturation, 55)
                return min(95, base + uncovered * 5)

    return 60  # 默认中等竞争空间


def _score_persona_fit(topic: str, project_id: str, db: Session | None = None) -> int:
    """
    人设契合度分（0-100）
    优先读取 Persona 表中用户配置的 content_pillars，降级到通用关键词
    """
    content_pillars: list[str] = []

    # 优先从 Persona 表读取用户配置的内容支柱
    if db:
        try:
            from ...models import Persona
            import json
            persona_row = db.execute(
                select(Persona).where(Persona.project_id == project_id)
            ).scalars().first()
            if persona_row and persona_row.content_pillars_json:
                pillars = json.loads(persona_row.content_pillars_json)
                if isinstance(pillars, list) and pillars:
                    content_pillars = [str(p) for p in pillars]
        except Exception:
            pass

    # 降级到通用关键词
    if not content_pillars:
        content_pillars = ["运营", "小红书", "内容", "创作", "涨粉", "变现", "营销", "品牌"]

    topic_lower = topic.lower()
    matches = sum(1 for kw in content_pillars if kw in topic_lower)

    if matches >= 3:
        return 90
    elif matches >= 2:
        return 75
    elif matches >= 1:
        return 60
    else:
        return 40


def _score_historical_performance(topic: str, db: Session, project_id: str) -> int:
    """
    历史同类效果分（0-100）
    基于相似话题的历史质量分
    """
    # 查找相似话题的历史记录
    topic_words = re.findall(r"[\u4e00-\u9fa5]{2,4}", topic)

    if not topic_words:
        return 55

    # 查找话题记录
    records = db.execute(
        select(TopicRecord)
        .where(TopicRecord.project_id == project_id)
        .order_by(TopicRecord.avg_performance_score.desc())
        .limit(20)
    ).scalars().all()

    similar_scores = []
    for rec in records:
        for word in topic_words:
            if word in rec.topic_text:
                similar_scores.append(rec.avg_performance_score)
                break

    if similar_scores:
        return min(95, int(mean(similar_scores)))

    # 查找历史会话
    sessions = db.execute(
        select(ContentSession)
        .where(
            ContentSession.project_id == project_id,
            ContentSession.quality_score.isnot(None),
        )
        .order_by(ContentSession.created_at.desc())
        .limit(20)
    ).scalars().all()

    similar_session_scores = []
    for s in sessions:
        for word in topic_words:
            if word in (s.topic or ""):
                similar_session_scores.append(s.quality_score or 0)
                break

    if similar_session_scores:
        return min(95, int(mean(similar_session_scores)))

    return 55  # 无历史数据，默认中等


def _score_creation_difficulty(topic: str) -> int:
    """
    创作难度分（0-100）
    难度低 = 高分（容易创作 = 更可能执行）
    """
    # 简单话题特征（容易创作）
    easy_patterns = [
        r"[0-9]+个",  # 数字列表
        r"如何|怎么|方法|技巧",  # 方法类
        r"避坑|踩坑|错误",  # 避坑类
        r"入门|新手|基础",  # 入门类
    ]

    # 复杂话题特征（难以创作）
    hard_patterns = [
        r"深度|全面|系统|完整",  # 需要大量内容
        r"数据|报告|分析",  # 需要数据支撑
        r"对比|测评",  # 需要实测
    ]

    easy_count = sum(1 for p in easy_patterns if re.search(p, topic))
    hard_count = sum(1 for p in hard_patterns if re.search(p, topic))

    base = 65
    score = base + easy_count * 10 - hard_count * 15
    return max(20, min(95, score))


def _check_topic_cooldown(topic: str, db: Session, project_id: str) -> bool:
    """检查话题是否在冷却期"""
    rec = db.execute(
        select(TopicRecord)
        .where(
            TopicRecord.project_id == project_id,
            TopicRecord.topic_text == topic,
        )
    ).scalars().first()

    if not rec or not rec.should_avoid_until:
        return False

    avoid_until = rec.should_avoid_until
    if avoid_until.tzinfo is None:
        avoid_until = avoid_until.replace(tzinfo=timezone.utc)

    return avoid_until > datetime.now(timezone.utc)


def _check_recent_similarity(topic: str, db: Session, project_id: str, days: int = 14) -> bool:
    """
    检查近14天是否有相似话题（避重）
    相似度 > 70% 则降权
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    recent_sessions = db.execute(
        select(ContentSession)
        .where(
            ContentSession.project_id == project_id,
            ContentSession.created_at >= cutoff,
        )
        .order_by(ContentSession.created_at.desc())
        .limit(30)
    ).scalars().all()

    topic_words = set(re.findall(r"[\u4e00-\u9fa5]{2,4}", topic))
    if not topic_words:
        return False

    for session in recent_sessions:
        session_words = set(re.findall(r"[\u4e00-\u9fa5]{2,4}", session.topic or ""))
        if not session_words:
            continue
        # 计算词汇重叠率
        overlap = len(topic_words & session_words) / max(len(topic_words), len(session_words))
        if overlap > 0.7:
            return True

    return False


def score_topic_potential(
    topic: str,
    db: Session,
    project_id: str,
    use_ai: bool = True,
) -> dict[str, Any]:
    """
    多维度评估话题潜力分

    Args:
        topic: 话题文本
        db: 数据库会话
        project_id: 项目ID
        use_ai: 是否使用AI增强评估

    Returns:
        {
            "potential_score": int (0-100),
            "dimension_scores": {
                "trend_momentum": int,
                "competition_space": int,
                "persona_fit": int,
                "historical_performance": int,
                "creation_difficulty": int,
            },
            "is_cooling_down": bool,
            "has_recent_similar": bool,
            "recommendation": "immediate" | "plan" | "skip",
            "reason": str
        }
    """
    # 检查冷却期
    is_cooling = _check_topic_cooldown(topic, db, project_id)
    if is_cooling:
        return {
            "potential_score": 0,
            "dimension_scores": {},
            "is_cooling_down": True,
            "has_recent_similar": False,
            "recommendation": "skip",
            "reason": "话题在冷却期内",
        }

    # 计算5个维度分数
    trend = _score_trend_momentum(topic, db, project_id)
    competition = _score_competition_space(topic, db, project_id)
    persona = _score_persona_fit(topic, project_id, db=db)
    historical = _score_historical_performance(topic, db, project_id)
    difficulty = _score_creation_difficulty(topic)

    # 加权计算潜力分
    potential_score = int(
        trend * 0.25
        + competition * 0.25
        + persona * 0.20
        + historical * 0.20
        + difficulty * 0.10
    )

    # 检查近期相似话题（降权）
    has_similar = _check_recent_similarity(topic, db, project_id)
    if has_similar:
        potential_score = int(potential_score * 0.7)  # 降权30%

    # AI增强评估（只在 potential_score >= 50 时才调用，避免对必然 SKIPPED 的话题浪费 token）
    if use_ai and potential_score >= 50:
        try:
            from ..external.deepseek_gateway import call_deepseek_json
            prompt = f"""评估以下小红书话题的内容潜力：

话题：{topic}

初步评分：
- 热度趋势：{trend}
- 竞争空间：{competition}
- 人设契合：{persona}
- 历史效果：{historical}
- 创作难度：{difficulty}
- 综合分：{potential_score}

请给出：
1. 最终潜力分（0-100，可在初步分基础上±15调整）
2. 最佳切入角度提示（20字内）
3. 时效性（urgent/normal/evergreen）

返回JSON：{{"score": 75, "angle_hint": "从用户痛点切入", "urgency": "normal"}}"""

            result = call_deepseek_json(prompt, role="topic_scorer")
            ai_score = int(result.get("score", potential_score))
            # 限制AI调整幅度
            potential_score = max(potential_score - 15, min(potential_score + 15, ai_score))
            angle_hint = result.get("angle_hint", "")
            urgency = result.get("urgency", "normal")
        except Exception:
            angle_hint = ""
            urgency = "normal"
    else:
        angle_hint = ""
        urgency = "normal"

    # 生成推荐
    if potential_score >= 75:
        recommendation = "immediate"
        reason = f"综合潜力分{potential_score}，建议24h内发布"
    elif potential_score >= 50:
        recommendation = "plan"
        reason = f"综合潜力分{potential_score}，建议本周内发布"
    else:
        recommendation = "skip"
        reason = f"综合潜力分{potential_score}低于50，本轮跳过"

    if has_similar:
        reason += "（近14天有相似话题，已降权）"

    return {
        "potential_score": potential_score,
        "dimension_scores": {
            "trend_momentum": trend,
            "competition_space": competition,
            "persona_fit": persona,
            "historical_performance": historical,
            "creation_difficulty": difficulty,
        },
        "is_cooling_down": False,
        "has_recent_similar": has_similar,
        "recommendation": recommendation,
        "reason": reason,
        "angle_hint": angle_hint,
        "urgency": urgency,
    }


def expand_topic_candidates(
    base_topic: str,
    use_ai: bool = True,
) -> list[str]:
    """
    基于核心话题扩展5-10个衍生话题（TopicExpander）

    Args:
        base_topic: 核心话题
        use_ai: 是否使用AI

    Returns:
        衍生话题列表
    """
    if use_ai:
        try:
            from ..external.deepseek_gateway import call_deepseek_json
            prompt = f"""基于以下核心话题，扩展5-8个差异化的小红书内容话题：

核心话题：{base_topic}

要求：
1. 每个话题都有独特的切入角度
2. 话题长度10-25字
3. 适合小红书平台风格
4. 覆盖不同受众群体

返回JSON：{{"topics": ["话题1", "话题2", ...]}}"""

            result = call_deepseek_json(prompt, role="topic_expander")
            topics = result.get("topics", [])
            if isinstance(topics, list) and topics:
                return [str(t) for t in topics[:8]]
        except Exception:
            pass

    # 降级：规则扩展
    templates = [
        f"{base_topic}新手避坑指南",
        f"{base_topic}进阶技巧分享",
        f"我用{base_topic}的真实经历",
        f"{base_topic}常见误区盘点",
        f"关于{base_topic}，你可能想错了",
        f"{base_topic}实操步骤详解",
    ]
    return templates
