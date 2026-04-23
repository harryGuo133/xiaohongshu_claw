"""
CoverConceptDesigner - 封面概念设计器

生成封面设计概念和视觉建议。
"""

import random
from typing import Any, Dict


def design_cover_concept(
    topic: str,
    draft: Dict[str, Any],
) -> Dict[str, Any]:
    """
    设计封面概念
    
    Args:
        topic: 话题
        draft: 草稿内容
        
    Returns:
        封面设计概念
    """
    title = draft.get("title", topic)
    
    return {
        "visual_concept": f"{_short_text(title, 30)}封面建议采用高对比+大字标题",
        "color_mood": random.choice(["清爽蓝白", "暖色强调", "极简黑白", "活力橙黄"]),
        "text_overlay_suggestion": f"{_short_text(topic, 10)} 3个关键信号",
        "image_search_keywords": [_short_text(topic, 18), "内容运营", "趋势分析"],
        "reject_styles": ["花哨拼贴", "低对比背景", "过度滤镜"],
        "layout_type": random.choice(["上下分割", "左右分割", "中心聚焦", "九宫格"]),
    }


def _short_text(text: str, limit: int = 100) -> str:
    """截断文本"""
    raw = " ".join((text or "").split())
    return raw[: max(20, min(limit, 120))]
