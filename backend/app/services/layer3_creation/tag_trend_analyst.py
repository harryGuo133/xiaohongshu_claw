"""
TagTrendAnalyst - 标签趋势分析器

基于知识图谱选择最优标签组合。
"""

from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import TopicRecord, Pattern


def select_trending_tags(
    db: Session,
    project_id: str,
    topic: str,
    hint_tags: List[str] = None,
    limit: int = 5,
) -> List[str]:
    """
    选择趋势标签
    
    Args:
        db: 数据库会话
        project_id: 项目ID
        topic: 话题
        hint_tags: 提示标签
        limit: 返回数量
        
    Returns:
        标签列表
    """
    candidates: List[str] = []
    
    # 1. 添加提示标签
    for t in (hint_tags or []):
        key = _short_text(str(t).replace("#", ""), 10)
        if key:
            candidates.append(f"#{key}")
    
    # 2. 从高分话题中提取标签
    best_topics = (
        db.execute(
            select(TopicRecord)
            .where(TopicRecord.project_id == project_id)
            .order_by(TopicRecord.avg_performance_score.desc(), TopicRecord.updated_at.desc())
            .limit(3)
        )
        .scalars()
        .all()
    )
    
    for row in best_topics:
        raw = _short_text(row.topic_text, 8)
        if raw:
            candidates.append(f"#{raw}")
    
    # 3. 从高分模式中提取标签
    best_patterns = (
        db.execute(
            select(Pattern)
            .where(Pattern.project_id == project_id)
            .order_by(Pattern.avg_performance_score.desc(), Pattern.updated_at.desc())
            .limit(2)
        )
        .scalars()
        .all()
    )
    
    for p in best_patterns:
        tag = _short_text(p.name.replace("_", ""), 10)
        if tag:
            candidates.append(f"#{tag}")
    
    # 4. 添加话题本身和通用标签
    candidates.extend([f"#{_short_text(topic, 8)}", "#运营", "#小红书"])
    
    # 去重
    out: List[str] = []
    for x in candidates:
        if x not in out:
            out.append(x)
    
    return out[:limit]


def _short_text(text: str, limit: int = 100) -> str:
    """截断文本"""
    raw = " ".join((text or "").split())
    return raw[: max(20, min(limit, 120))]
