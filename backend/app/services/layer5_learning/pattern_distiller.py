"""
PatternDistiller - 模式提炼器 (Layer 5: 学习层)

从历史会话中提炼爆款规律，更新Pattern知识库：
- 分析高分内容的共同特征
- 提炼标题结构、内容格式、话题类型规律
- 更新Pattern表供Layer 2使用

"""

from __future__ import annotations

import re
from collections import Counter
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


# 标题结构识别
_TITLE_PATTERNS = {
    "number-list": re.compile(r"[0-9０-９]+\s*[个条点步]|第[一二三四五六七八九十]+"),
    "question-hook": re.compile(r"[？?]|为什么|怎么|如何"),
    "contrast-reveal": re.compile(r"vs|VS|对比|区别|没想到|竟然|原来"),
    "how-to-guide": re.compile(r"干货|攻略|教程|指南|方法|技巧"),
    "story-experience": re.compile(r"我|亲测|真实|经历|故事"),
    "data-driven": re.compile(r"[0-9]+%|数据|统计|调研"),
}


def _identify_title_pattern(title: str) -> str:
    """识别标题结构模式"""
    for pattern_name, pattern_re in _TITLE_PATTERNS.items():
        if pattern_re.search(title):
            return pattern_name
    return "plain-summary"


def distill_patterns_from_sessions(
    db: Session,
    project_id: str,
    days: int = 30,
    min_quality_score: int = 70,
    limit: int = 50,
) -> dict[str, Any]:
    """
    从历史会话中提炼爆款模式

    Args:
        db: 数据库会话
        project_id: 项目ID
        days: 分析天数
        min_quality_score: 高质量内容的最低分数
        limit: 最大分析条数

    Returns:
        {
            "patterns_created": int,
            "patterns_updated": int,
            "top_patterns": [dict],
            "summary": str
        }
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(7, min(days, 120)))

    # 获取高质量会话
    sessions = db.execute(
        select(ContentSession)
        .where(
            ContentSession.project_id == project_id,
            ContentSession.created_at >= cutoff,
            ContentSession.quality_score >= min_quality_score,
        )
        .order_by(ContentSession.quality_score.desc())
        .limit(max(10, min(limit, 200)))
    ).scalars().all()

    if not sessions:
        return {
            "patterns_created": 0,
            "patterns_updated": 0,
            "top_patterns": [],
            "summary": f"近{days}天无高质量会话（质量分≥{min_quality_score}），暂无可提炼模式",
        }

    # 统计各模式出现频率和平均质量分
    pattern_data: dict[str, dict[str, Any]] = {}

    for session in sessions:
        # 从payload获取标题和格式
        payload_row = db.execute(
            select(ContentSessionPayload)
            .where(ContentSessionPayload.session_id == session.id)
        ).scalars().first()

        title = session.topic  # 默认用话题
        fmt = "unknown"

        if payload_row:
            pkg = _json_loads(payload_row.package_json)
            if isinstance(pkg, dict):
                note = pkg.get("note")
                if isinstance(note, dict):
                    title = note.get("title") or title
                    fmt = note.get("format") or fmt

        # 识别标题模式
        title_pattern = _identify_title_pattern(str(title))
        combined_key = f"{title_pattern}+{fmt}" if fmt != "unknown" else title_pattern

        if combined_key not in pattern_data:
            pattern_data[combined_key] = {
                "name": combined_key,
                "pattern_type": "structure",
                "scores": [],
                "count": 0,
            }

        pattern_data[combined_key]["scores"].append(session.quality_score or 0)
        pattern_data[combined_key]["count"] += 1

    # 更新Pattern表
    created = 0
    updated = 0
    top_patterns = []

    for pattern_key, data in sorted(
        pattern_data.items(),
        key=lambda x: mean(x[1]["scores"]),
        reverse=True
    )[:10]:
        avg_score = int(round(mean(data["scores"])))
        count = data["count"]
        success_count = sum(1 for s in data["scores"] if s >= min_quality_score)

        # 查找或创建Pattern记录
        existing = db.execute(
            select(Pattern)
            .where(
                Pattern.project_id == project_id,
                Pattern.name == pattern_key,
            )
        ).scalars().first()

        if existing:
            # 更新现有模式（滑动平均）
            old_count = existing.usage_count or 0
            old_avg = existing.avg_performance_score or 0
            new_avg = int(round((old_avg * old_count + avg_score * count) / max(1, old_count + count)))
            existing.usage_count = old_count + count
            existing.success_count = (existing.success_count or 0) + success_count
            existing.avg_performance_score = new_avg
            # 更新置信度
            total = existing.usage_count
            if total >= 20:
                existing.confidence = "high"
            elif total >= 10:
                existing.confidence = "medium"
            updated += 1
        else:
            # 创建新模式
            new_pattern = Pattern(
                project_id=project_id,
                name=pattern_key,
                pattern_type="structure",
                avg_performance_score=avg_score,
                usage_count=count,
                success_count=success_count,
                status="active",
                confidence="low" if count < 5 else "medium",
            )
            db.add(new_pattern)
            created += 1

        top_patterns.append({
            "name": pattern_key,
            "avg_score": avg_score,
            "count": count,
            "success_rate": round(success_count / count * 100, 1),
        })

    db.flush()

    # 废弃连续3次低分的模式（status → deprecated）
    _deprecate_underperforming_patterns(db, project_id, min_quality_score)

    best = top_patterns[0] if top_patterns else None
    summary = (
        f"近{days}天分析{len(sessions)}条高质量会话，"
        f"提炼{created}个新模式，更新{updated}个已有模式。"
        + (f"最优模式：{best['name']}（平均{best['avg_score']}分）" if best else "")
    )

    return {
        "patterns_created": created,
        "patterns_updated": updated,
        "top_patterns": top_patterns[:5],
        "summary": summary,
    }


def _deprecate_underperforming_patterns(
    db: Session,
    project_id: str,
    threshold: int = 70,
) -> int:
    """
    废弃连续3次低分的模式

    规则：usage_count >= 3 且 avg_performance_score < threshold 且 success_rate < 30%
    """
    deprecated = 0
    patterns = db.execute(
        select(Pattern)
        .where(
            Pattern.project_id == project_id,
            Pattern.status == "active",
            Pattern.usage_count >= 3,
        )
    ).scalars().all()

    for p in patterns:
        if p.usage_count == 0:
            continue
        success_rate = (p.success_count or 0) / p.usage_count * 100
        avg_score = p.avg_performance_score or 0

        # 连续低分判定：均分低于阈值 且 成功率低于30%
        if avg_score < threshold - 10 and success_rate < 30:
            p.status = "deprecated"
            deprecated += 1

    if deprecated > 0:
        db.flush()

    return deprecated
