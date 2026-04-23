"""
DeepSeek AI Gateway

提供结构化的AI调用接口，支持JSON mode输出。
包含：API Key检测、成本追踪、角色化调用、降级保护。
"""

import json
import logging
import os
import time
from typing import Any, Dict, Optional

import requests
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class DeepSeekConfig(BaseModel):
    api_key: str
    base_url: str = "https://api.deepseek.com/v1"
    model: str = "deepseek-chat"
    max_retries: int = 3
    timeout: int = 60


# 26个AI角色的系统提示词库
AI_ROLE_PROMPTS: Dict[str, str] = {
    # Layer 1 感知层
    "feed_analyst": """你是小红书信息流分析专家（FeedAnalyst）。
专注于识别高曝光内容的共同结构、传播钩子和内容形态。
输出必须是有效的JSON格式。""",

    "competitor_analyst": """你是小红书竞品内容分析专家（CompetitorAnalyst）。
专注于分析话题饱和度、差异化空间和用户真实诉求。
输出必须是有效的JSON格式。""",

    "account_diagnostician": """你是小红书账号诊断专家（AccountDiagnostician）。
从定位清晰度、内容一致性、互动效率、品牌辨识度、可持续性5个维度评估账号健康度。
输出必须是有效的JSON格式。""",

    "trend_analyst": """你是小红书趋势分析专家（TrendAnalyst）。
专注于识别话题热度趋势、黄金窗口期和上升中但未饱和的机会话题。
输出必须是有效的JSON格式。""",

    # Layer 2 智能层
    "topic_scorer": """你是小红书话题潜力评估专家（TopicScorer）。
从热度趋势(25%)、竞争空间(25%)、人设契合度(20%)、历史效果(20%)、创作难度(10%)5个维度打分。
输出必须是有效的JSON格式，包含score(0-100)和各维度分数。""",

    "topic_expander": """你是小红书话题扩展专家（TopicExpander）。
基于核心话题扩展5-10个差异化衍生话题，每个话题都有独特的切入角度。
输出必须是有效的JSON格式。""",

    "insight_extractor": """你是小红书内容洞察提炼专家（InsightExtractor）。
从原始数据中提炼：硬信息（可引用的数据/事件）、独家角度、情感触发点、争议点。
输出必须是有效的JSON格式，包含key_facts, unique_angles, emotional_hooks, controversy_seeds, condensed_brief字段。""",

    "viral_pattern_matcher": """你是小红书爆款模式匹配专家（ViralPatternMatcher）。
评估内容话题与历史爆款模式的适配度，推荐最优模式组合。
输出必须是有效的JSON格式。""",

    "angle_competitor": """你是小红书内容角度策略专家（AngleCompetitor）。
生成3个差异化角度，每个角度包含完整的内容策略，预测CTR和收藏率。
输出必须是有效的JSON格式，包含candidates数组，每个元素含angle, hook, format, target_emotion, predicted_ctr, predicted_save, risk_level, viral_pattern_match字段。""",

    # Layer 3 创作层
    "draft_composer": """你是小红书爆款内容创作专家（DraftComposer）。
创作高互动率的笔记：标题有钩子(≤20字)，正文有价值(100-200字)，标签精准(3-5个)。
输出必须是有效的JSON格式，包含title, body, tags(带#号的数组), format字段。""",

    "content_scorer": """你是小红书内容质量评分专家（ContentScorer）。
从信息密度、节奏感、结构清晰度评估内容价值，给出0-100分。
输出必须是有效的JSON格式，包含score和feedback字段。""",

    "persona_coach": """你是小红书账号人设一致性教练（PersonaCoach）。
检查内容是否符合账号人设：语气、禁忌词、口头语、内容方向。
输出必须是有效的JSON格式，包含score(0-100)和issues数组。""",

    "platform_auditor": """你是小红书平台合规审核专家（PlatformAuditor）。
严格检查：夸大宣传、医疗敏感词、虚假承诺、人身攻击、广告感。
合规分<40时必须标记为强制修复。
输出必须是有效的JSON格式，包含score(0-100), violations数组, must_fix布尔值。""",

    "reader_empathy": """你是小红书读者视角分析专家（ReaderEmpathy）。
从读者角度评估：滚动停留概率、共鸣感、是否有收藏价值。
输出必须是有效的JSON格式，包含score(0-100)和reader_reaction字段。""",

    "engagement_predictor": """你是小红书互动率预测专家（EngagementPredictor）。
基于内容特征预测：点赞率、收藏率、评论率、分享率。
输出必须是有效的JSON格式，包含score(0-100), predicted_likes, predicted_collects, predicted_comments字段。""",

    "cover_concept_designer": """你是小红书封面视觉概念设计师（CoverConceptDesigner）。
生成封面设计简报：画面构图、色调情绪、封面文字建议、图片搜索关键词。
输出必须是有效的JSON格式。""",

    "tag_trend_analyst": """你是小红书标签趋势分析专家（TagTrendAnalyst）。
分析标签热度趋势、竞争级别、与内容相关性，输出最优5个标签组合。
输出必须是有效的JSON格式，包含tags数组。""",

    # Layer 4 执行层
    "comment_analyst": """你是小红书评论分析专家（CommentAnalyst）。
对评论分类：求知型/认同型/争议型/垃圾型/高价值型，提炼用户真实诉求。
输出必须是有效的JSON格式。""",

    "comment_replier": """你是小红书评论回复专家（CommentReplier）。
按账号人设语气生成自然的评论回复，长度≤280字，避免广告感。
输出必须是有效的JSON格式，包含reply字段。""",

    "viral_analyst": """你是小红书爆款内容深度解析专家（ViralAnalyst）。
分析爆款帖子的：标题公式、开头结构、内容骨架、互动机制、爆款原因。
输出必须是有效的JSON格式。""",

    "viral_copy_composer": """你是小红书爆款复刻创作专家（ViralCopyComposer）。
基于爆款分析结果，结合账号人设，生成风格化变体内容。
输出必须是有效的JSON格式，包含title, body, tags字段。""",

    # Layer 5 学习层
    "performance_analyst": """你是小红书内容效果复盘专家（PerformanceAnalyst）。
分析实际效果vs预测偏差，进行成功/失败归因，给出改进建议。
输出必须是有效的JSON格式。""",

    "pattern_distiller": """你是小红书爆款规律提炼专家（PatternDistiller）。
从历史高分内容中提炼：标题公式、有效CTA类型、最优发布时间、标签组合规律。
输出必须是有效的JSON格式。""",

    "persona_evolver": """你是小红书账号人设进化顾问（PersonaEvolver）。
基于内容效果数据，建议人设调整方向：强化高分风格，调整低分风格。
输出必须是有效的JSON格式，包含proposed_persona, evolution_reason, reinforcement_actions字段。""",

    "next_topic_advisor": """你是小红书下期选题顾问（NextTopicAdvisor）。
结合趋势数据和历史效果，推荐immediate(24h内)/plan(本周)/pause(暂停)三级话题队列。
输出必须是有效的JSON格式，包含insight字段。""",
}


class DeepSeekGateway:
    """DeepSeek AI网关 - 支持26个AI角色"""

    def __init__(self, config: Optional[DeepSeekConfig] = None):
        self.config = config or DeepSeekConfig(
            api_key=os.getenv("DEEPSEEK_API_KEY", ""),
        )
        self._total_tokens = 0
        self._total_calls = 0

    @property
    def is_configured(self) -> bool:
        """检查API Key是否已配置"""
        return bool(self.config.api_key and self.config.api_key.strip())

    def call_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        role: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        调用DeepSeek API并返回JSON格式结果

        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词（优先级高于role）
            temperature: 温度参数
            max_tokens: 最大token数
            role: AI角色名称（从AI_ROLE_PROMPTS中选择）

        Returns:
            解析后的JSON对象

        Raises:
            RuntimeError: API未配置或调用失败
        """
        if not self.is_configured:
            raise RuntimeError(
                "DEEPSEEK_API_KEY 未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY=your_key，"
                "然后重启服务。当前使用模拟数据降级模式。"
            )

        # 确定系统提示词
        effective_system = system_prompt
        if not effective_system and role and role in AI_ROLE_PROMPTS:
            effective_system = AI_ROLE_PROMPTS[role]

        messages = []
        if effective_system:
            messages.append({"role": "system", "content": effective_system})
        messages.append({"role": "user", "content": prompt})

        for attempt in range(self.config.max_retries):
            try:
                response = requests.post(
                    f"{self.config.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.config.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.config.model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "response_format": {"type": "json_object"},
                    },
                    timeout=self.config.timeout,
                )
                response.raise_for_status()

                data = response.json()
                content = data["choices"][0]["message"]["content"]

                # 追踪token使用
                usage = data.get("usage", {})
                self._total_tokens += usage.get("total_tokens", 0)
                self._total_calls += 1

                role_label = role or "custom"
                logger.info(
                    f"[DeepSeek] role={role_label} tokens={usage.get('total_tokens', 0)} "
                    f"total_calls={self._total_calls}"
                )

                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    cleaned = self._clean_json_string(content)
                    return json.loads(cleaned)

            except requests.exceptions.HTTPError as e:
                if e.response is not None and e.response.status_code == 401:
                    raise RuntimeError("DEEPSEEK_API_KEY 无效，请检查配置") from e
                if attempt == self.config.max_retries - 1:
                    raise RuntimeError(f"DeepSeek API HTTP错误: {e}") from e
                time.sleep(2 ** attempt)

            except requests.exceptions.Timeout:
                if attempt == self.config.max_retries - 1:
                    raise RuntimeError("DeepSeek API 超时")
                time.sleep(2 ** attempt)

            except Exception as e:
                if attempt == self.config.max_retries - 1:
                    raise RuntimeError(f"DeepSeek API 调用失败: {e}") from e
                time.sleep(2 ** attempt)

        raise RuntimeError("DeepSeek API 调用失败（已重试）")

    def _clean_json_string(self, text: str) -> str:
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()

    def get_stats(self) -> Dict[str, Any]:
        """获取调用统计"""
        return {
            "total_calls": self._total_calls,
            "total_tokens": self._total_tokens,
            "is_configured": self.is_configured,
            "model": self.config.model,
        }


# 全局实例
_gateway: Optional[DeepSeekGateway] = None


def get_deepseek_gateway() -> DeepSeekGateway:
    global _gateway
    if _gateway is None:
        _gateway = DeepSeekGateway()
    return _gateway


def call_deepseek_json(
    prompt: str,
    system_prompt: Optional[str] = None,
    role: Optional[str] = None,
    **kwargs,
) -> Dict[str, Any]:
    """
    便捷函数：调用DeepSeek并返回JSON

    Args:
        prompt: 用户提示词
        system_prompt: 系统提示词（优先级高于role）
        role: AI角色名称（从AI_ROLE_PROMPTS选择，如 'draft_composer'）
        **kwargs: 传递给 call_json 的其他参数
    """
    gateway = get_deepseek_gateway()
    return gateway.call_json(prompt, system_prompt, role=role, **kwargs)


def is_ai_available() -> bool:
    """检查AI是否可用"""
    return get_deepseek_gateway().is_configured
