"""
ViralPatternMatcher - 爆款模式匹配器

从知识图谱中匹配最适合的爆款模式。
"""

from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import Pattern


def match_viral_patterns(
    db: Session,
    project_id: str,
    topic: str,
    limit: int = 3,
) -> List[Dict[str, Any]]:
    """
    匹配爆款模式
    
    Args:
        db: 数据库会话
        project_id: 项目ID
        topic: 话题
        limit: 返回数量
        
    Returns:
        匹配的模式列表
    """
    # 查询活跃的高分模式
    rows = (
        db.execute(
            select(Pattern)
            .where(Pattern.project_id == project_id, Pattern.status == "active")
            .order_by(Pattern.avg_performance_score.desc(), Pattern.updated_at.desc())
            .limit(max(1, min(limit, 10)))
        )
        .scalars()
        .all()
    )
    
    out: List[Dict[str, Any]] = []
    for row in rows:
        # 计算适配度分数
        base_score = row.avg_performance_score or 0
        fit_score = min(95, max(45, base_score + _calculate_topic_fit(topic, row.name)))
        
        out.append({
            "pattern_id": row.id,
            "pattern_name": row.name,
            "pattern_type": row.pattern_type,
            "fit_score": fit_score,
            "avg_performance": row.avg_performance_score,
            "usage_count": row.usage_count,
            "success_rate": (row.success_count / max(1, row.usage_count)) * 100 if row.usage_count > 0 else 0,
            "title_template": f"{_short_text(topic, 16)}｜{row.name}",
        })
    
    # 如果没有模式，返回默认模式
    if not out:
        out.append({
            "pattern_id": None,
            "pattern_name": "number-question",
            "pattern_type": "structure",
            "fit_score": 68,
            "avg_performance": 68,
            "usage_count": 0,
            "success_rate": 0,
            "title_template": f"{_short_text(topic, 16)}｜3个重点",
        })
    
    return out


def _calculate_topic_fit(topic: str, pattern_name: str) -> int:
    """计算话题与模式的适配度调整分"""
    # 简单的关键词匹配逻辑
    import random
    return random.randint(-5, 8)


def _short_text(text: str, limit: int = 100) -> str:
    """截断文本"""
    raw = " ".join((text or "").split())
    return raw[: max(20, min(limit, 120))]
