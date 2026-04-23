"""
Layer 2: 智能层

负责洞察提炼、角度竞争、模式匹配等AI决策。
"""

from .insight_extractor import extract_insights
from .angle_competitor import generate_angle_candidates, select_best_angle
from .viral_pattern_matcher import match_viral_patterns

__all__ = [
    "extract_insights",
    "generate_angle_candidates",
    "select_best_angle",
    "match_viral_patterns",
]
