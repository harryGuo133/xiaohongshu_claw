"""
AngleCompetitor - 3角度竞争生成器 (Layer 2: 智能层)

生成3个竞争角度，预测CTR和收藏率，选出最优角度。
支持校准参数：从PatternDistiller的历史数据校准预测精度。
"""

from __future__ import annotations

import random
from typing import Any

from ..external.deepseek_gateway import call_deepseek_json, is_ai_available


def _get_calibration_bias(db: Any, project_id: str) -> float:
    """
    从历史数据获取预测校准偏差

    原始架构要求：PatternDistiller 更新 AngleCompetitor 的 predicted_ctr 校准参数
    如果历史预测偏高，则下调预测值；偏低则上调。
    """
    try:
        from sqlalchemy import select
        from ...models import ContentSession
        from sqlalchemy.orm import Session

        if not hasattr(db, 'execute'):
            return 0.0

        # 查找有metrics的会话，计算预测偏差
        sessions = db.execute(
            select(ContentSession)
            .where(
                ContentSession.project_id == project_id,
                ContentSession.metrics_json.isnot(None),
                ContentSession.quality_score.isnot(None),
            )
            .limit(20)
        ).scalars().all()

        if len(sessions) < 5:
            return 0.0

        import json
        deviations = []
        for s in sessions:
            try:
                metrics = json.loads(s.metrics_json or "{}")
                actual = min(100, metrics.get("engagement_score", 0) // 2)
                predicted = s.quality_score or 70
                deviations.append(actual - predicted)
            except Exception:
                pass

        if not deviations:
            return 0.0

        avg_deviation = sum(deviations) / len(deviations)
        # 限制校准幅度在 ±15 之间
        return max(-15.0, min(15.0, avg_deviation * 0.5))
    except Exception:
        return 0.0


def generate_angle_candidates(
    topic: str,
    insight_bundle: dict[str, Any],
    patterns: list[dict[str, Any]],
    use_ai: bool = True,
    db: Any = None,
    project_id: str = "",
) -> list[dict[str, Any]]:
    """
    生成3个角度候选

    Args:
        topic: 话题
        insight_bundle: 洞察包（含key_facts/unique_angles/emotional_hooks）
        patterns: 匹配的爆款模式
        use_ai: 是否使用AI
        db: 数据库会话（用于校准参数）
        project_id: 项目ID（用于校准参数）

    Returns:
        3个角度候选列表，每个含 angle/hook/format/target_emotion/predicted_ctr/predicted_save
    """
    # 获取校准偏差
    calibration_bias = _get_calibration_bias(db, project_id) if db and project_id else 0.0

    if not use_ai or not is_ai_available():
        candidates = [
            {
                "angle": f"{topic}角度1：反常识",
                "hook": f"别急着下结论，先看这3个信号：{topic}",
                "format": "list",
                "target_emotion": "惊讶",
                "predicted_ctr": min(95, max(30, random.randint(65, 85) + int(calibration_bias))),
                "predicted_save": min(95, max(30, random.randint(60, 85) + int(calibration_bias))),
                "risk_level": "low",
                "viral_pattern_match": patterns[0]["pattern_name"] if patterns else "number-question",
            },
            {
                "angle": f"{topic}角度2：对比验证",
                "hook": f"我试了3种方法，只有这个有效：{topic}",
                "format": "story",
                "target_emotion": "共鸣",
                "predicted_ctr": min(95, max(30, random.randint(60, 80) + int(calibration_bias))),
                "predicted_save": min(95, max(30, random.randint(55, 80) + int(calibration_bias))),
                "risk_level": "low",
                "viral_pattern_match": patterns[1]["pattern_name"] if len(patterns) > 1 else "story-result",
            },
            {
                "angle": f"{topic}角度3：数据说话",
                "hook": f"用数据告诉你：{topic}的真相",
                "format": "data",
                "target_emotion": "信任",
                "predicted_ctr": min(95, max(30, random.randint(55, 75) + int(calibration_bias))),
                "predicted_save": min(95, max(30, random.randint(50, 75) + int(calibration_bias))),
                "risk_level": "mid",
                "viral_pattern_match": patterns[2]["pattern_name"] if len(patterns) > 2 else "data-driven",
            },
        ]
        return candidates

    # 构建洞察摘要
    key_facts = insight_bundle.get("key_facts", [])
    unique_angles = insight_bundle.get("unique_angles", [])
    emotional_hooks = insight_bundle.get("emotional_hooks", [])
    condensed_brief = insight_bundle.get("condensed_brief", "")

    # 构建模式参考
    pattern_refs = [
        f"- {p.get('pattern_name', '')}（适配度{p.get('fit_score', 0)}分，标题模板：{p.get('title_template', '')}）"
        for p in patterns[:3]
    ]

    prompt = f"""为小红书话题生成3个竞争角度：

话题：{topic}

洞察数据：
- 关键事实：{key_facts[:3]}
- 差异化角度：{unique_angles[:3]}
- 情感触发点：{emotional_hooks[:3]}
- 核心摘要：{condensed_brief}

可用爆款模式：
{chr(10).join(pattern_refs) if pattern_refs else '暂无历史模式'}

预测校准偏差：{calibration_bias:+.1f}（历史预测偏差，正数表示实际效果好于预测）

要求：
1. 生成3个差异化角度，每个角度使用不同的内容形式
2. 每个角度包含：
   - angle: 角度名称（10字内）
   - hook: 第一句话（直接可用，20字内）
   - format: 内容格式（list/story/data/question/opinion）
   - target_emotion: 目标情绪（共鸣/惊讶/向往/愤怒/信任）
   - predicted_ctr: 预测点击率（0-100，考虑校准偏差）
   - predicted_save: 预测收藏率（0-100，考虑校准偏差）
   - risk_level: 风险等级（low/mid/high）
   - viral_pattern_match: 匹配的爆款模式名称

返回JSON：{{"candidates": [角度1, 角度2, 角度3]}}"""

    try:
        result = call_deepseek_json(prompt, role="angle_competitor", temperature=0.8)
        candidates = result.get("candidates", [])
        if isinstance(candidates, list) and len(candidates) >= 3:
            # 应用校准偏差
            for c in candidates:
                if calibration_bias != 0:
                    c["predicted_ctr"] = min(95, max(30, int(c.get("predicted_ctr", 70) + calibration_bias)))
                    c["predicted_save"] = min(95, max(30, int(c.get("predicted_save", 65) + calibration_bias)))
            return candidates[:3]
        return generate_angle_candidates(topic, insight_bundle, patterns, use_ai=False)
    except Exception:
        return generate_angle_candidates(topic, insight_bundle, patterns, use_ai=False)


def select_best_angle(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """
    从候选角度中选择最优角度

    综合CTR（50%）和收藏率（50%）评分，选择最高分角度
    """
    if not candidates:
        raise ValueError("候选角度列表为空")

    for candidate in candidates:
        ctr = candidate.get("predicted_ctr", 0)
        save = candidate.get("predicted_save", 0)
        candidate["_score"] = ctr * 0.5 + save * 0.5

    return sorted(candidates, key=lambda x: x.get("_score", 0), reverse=True)[0]
