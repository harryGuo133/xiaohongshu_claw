"""
AccountMonitor - 账号监控器 (Layer 1: 感知层)

监控账号健康度，分析5个维度，生成优化建议。
支持真实MCP数据和模拟数据降级。
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timezone
from statistics import mean
from typing import Any

from sqlalchemy.orm import Session

from ..external.xhs_mcp_client import XHSMCPClient


def _save_account_profile(
    db: Session,
    project_id: str,
    user_data: dict[str, Any],
    health_score: int,
    dimensions: dict[str, int],
    trajectory: str,
    persona: dict[str, Any] | None = None,
) -> None:
    """将账号健康度快照写入 AccountProfile 表"""
    try:
        from ...models import AccountProfile
        profile = AccountProfile(
            project_id=project_id,
            xhs_user_id=str(user_data.get("user_id") or user_data.get("id") or ""),
            nickname=str(user_data.get("nickname") or user_data.get("name") or "")[:120],
            fans_count=int(user_data.get("fans") or user_data.get("followers") or 0),
            follows_count=int(user_data.get("follows") or user_data.get("following") or 0),
            interaction_count=int(user_data.get("interaction") or user_data.get("liked") or 0),
            notes_count=int(user_data.get("notes_count") or user_data.get("note_count") or 0),
            health_score=health_score,
            dimension_scores_json=json.dumps(dimensions, ensure_ascii=False),
            growth_trajectory=trajectory,
            persona_json=json.dumps(persona, ensure_ascii=False) if persona else None,
            snapshot_at=datetime.now(timezone.utc),
        )
        db.add(profile)
        db.flush()
    except Exception:
        pass  # 写入失败不影响主流程


def _analyze_dimensions_from_profile(profile: dict[str, Any]) -> dict[str, int]:
    """
    从用户资料分析5个维度得分

    维度：
    - positioning: 定位清晰度（基于简介和内容一致性）
    - consistency: 内容一致性（基于发布频率和风格）
    - engagement: 互动率（基于点赞/粉丝比）
    - brand: 品牌辨识度（基于头像、昵称、简介完整性）
    - sustainability: 可持续性（基于发布频率和内容质量）
    """
    user = profile.get("user") or profile

    fans = int(user.get("fans") or user.get("followers") or 0)
    follows = int(user.get("follows") or user.get("following") or 0)
    interaction = int(user.get("interaction") or user.get("liked") or 0)
    notes_count = int(user.get("notes_count") or user.get("note_count") or 0)
    desc = str(user.get("desc") or user.get("description") or "")
    nickname = str(user.get("nickname") or user.get("name") or "")

    # 定位清晰度：简介长度和关键词
    positioning = 60
    if len(desc) > 20:
        positioning += 15
    if len(desc) > 50:
        positioning += 10
    if any(kw in desc for kw in ["专注", "专业", "分享", "帮助", "教你"]):
        positioning += 10
    positioning = min(95, positioning)

    # 内容一致性：基于笔记数量和粉丝比
    consistency = 60
    if notes_count > 10:
        consistency += 10
    if notes_count > 50:
        consistency += 10
    if fans > 0 and notes_count > 0:
        notes_per_fan = notes_count / max(1, fans / 1000)
        if notes_per_fan > 5:
            consistency += 10
    consistency = min(90, consistency)

    # 互动率：点赞/粉丝比
    engagement = 50
    if fans > 0 and interaction > 0:
        engagement_rate = interaction / max(1, fans)
        if engagement_rate > 10:
            engagement = 85
        elif engagement_rate > 5:
            engagement = 75
        elif engagement_rate > 2:
            engagement = 65
        elif engagement_rate > 0.5:
            engagement = 55
    elif interaction > 1000:
        engagement = 65
    engagement = min(95, engagement)

    # 品牌辨识度：资料完整性
    brand = 50
    if nickname and len(nickname) > 2:
        brand += 10
    if desc and len(desc) > 10:
        brand += 15
    if fans > 100:
        brand += 10
    if fans > 1000:
        brand += 10
    brand = min(90, brand)

    # 可持续性：基于粉丝增长潜力
    sustainability = 60
    if notes_count > 20 and fans > 100:
        sustainability += 15
    if follows > 0 and fans / max(1, follows) > 2:
        sustainability += 10
    sustainability = min(88, sustainability)

    return {
        "positioning": positioning,
        "consistency": consistency,
        "engagement": engagement,
        "brand": brand,
        "sustainability": sustainability,
    }


def _analyze_growth_trajectory(profile: dict[str, Any]) -> str:
    """分析增长趋势（基于现有数据推断）"""
    user = profile.get("user") or profile
    fans = int(user.get("fans") or 0)
    interaction = int(user.get("interaction") or 0)
    notes_count = int(user.get("notes_count") or 0)

    if fans > 0 and notes_count > 0:
        avg_interaction_per_note = interaction / max(1, notes_count)
        if avg_interaction_per_note > 100:
            return "上升"
        elif avg_interaction_per_note > 20:
            return "平稳"
        else:
            return "下滑"

    return "平稳"


def _generate_priority_actions(dimensions: dict[str, int]) -> list[str]:
    """根据维度得分生成优先优化建议"""
    actions = []

    # 找出最低分的维度
    sorted_dims = sorted(dimensions.items(), key=lambda x: x[1])

    for dim_name, score in sorted_dims[:3]:
        if score < 65:
            if dim_name == "positioning":
                actions.append("完善账号简介，明确定位方向和目标受众")
            elif dim_name == "consistency":
                actions.append("保持稳定发布频率，建立内容风格一致性")
            elif dim_name == "engagement":
                actions.append("提高前3句钩子密度，增加互动引导语")
            elif dim_name == "brand":
                actions.append("优化封面统一性，强化品牌视觉识别")
            elif dim_name == "sustainability":
                actions.append("建立内容选题库，确保持续输出能力")

    if not actions:
        actions = ["继续保持当前内容质量", "尝试新的内容形式扩大受众"]

    return actions[:3]


def _simulate_account_monitor() -> dict[str, Any]:
    """模拟账号监控结果（MCP不可用时降级）"""
    dim = {
        "positioning": random.randint(55, 88),
        "consistency": random.randint(52, 86),
        "engagement": random.randint(48, 90),
        "brand": random.randint(50, 84),
        "sustainability": random.randint(55, 86),
    }
    score = int(round(mean(dim.values())))
    return {
        "health_score": score,
        "dimension_scores": dim,
        "growth_trajectory": random.choice(["上升", "平稳", "下滑"]),
        "priority_actions": [
            "优化封面统一性",
            "提高前3句钩子密度",
            "强化固定口头语",
        ],
        "competitor_gap": "互动率与头部竞品仍有差距，建议聚焦高意图话题。",
        "source": "simulated",
    }


def _ai_account_diagnostician(
    user_data: dict[str, Any],
    dimensions: dict[str, int],
    health_score: int,
    trajectory: str,
) -> dict[str, Any] | None:
    """
    AI-AccountDiagnostician：5维度AI评估 + 竞品横向对比

    原始架构要求：
    - 账号定位清晰度（0-10）
    - 内容结构一致性（0-10）
    - 互动转化效率（0-10）
    - 品牌辨识度（0-10）
    - 可持续性（0-10）
    - 竞品对比 + 诊断报告
    """
    try:
        from ..external.deepseek_gateway import call_deepseek_json

        fans = user_data.get("fans", 0)
        notes = user_data.get("notes_count", 0)
        interaction = user_data.get("interaction", 0)
        desc = user_data.get("desc", "")
        nickname = user_data.get("nickname", "")

        prompt = f"""作为小红书账号诊断专家（AccountDiagnostician），对以下账号进行深度诊断：

账号数据：
- 昵称：{nickname}
- 简介：{desc}
- 粉丝数：{fans}
- 笔记数：{notes}
- 获赞数：{interaction}

初步健康分：{health_score}/100
增长趋势：{trajectory}
维度分：{dimensions}

请生成专业诊断报告：
1. diagnosis_summary: 账号整体诊断摘要（50字内）
2. strengths: 账号优势（2条）
3. weaknesses: 核心问题（2条，要具体可执行）
4. competitor_gap: 与同赛道头部账号的差距分析
5. growth_roadmap: 30天增长路线图（3个阶段）
6. immediate_actions: 本周立即执行的3个动作

返回JSON格式。"""

        result = call_deepseek_json(prompt, role="account_diagnostician")
        result["source"] = "ai"
        return result
    except Exception:
        return None


def monitor_account(
    user_id: str | None = None,
    xsec_token: str | None = None,
    use_ai: bool = True,
    db: Session | None = None,
    project_id: str | None = None,
) -> dict[str, Any]:
    """
    账号监控 - 分析账号健康度

    Args:
        user_id: 用户ID（从Feed列表获取，可选）
        xsec_token: 访问令牌（从Feed列表获取，可选）
        use_ai: 是否使用AI增强分析（当前版本暂未使用）
        db: 数据库会话（可选，用于写入AccountProfile）
        project_id: 项目ID（可选，用于写入AccountProfile）

    Returns:
        {
            "health_score": int,
            "dimension_scores": {...},
            "growth_trajectory": str,
            "priority_actions": [str],
            "competitor_gap": str,
            "source": "mcp" | "simulated",
            "error": str | None
        }
    """
    # 如果没有提供user_id和xsec_token，无法调用user_profile
    if not user_id or not xsec_token:
        sim = _simulate_account_monitor()
        sim["error"] = "需要user_id和xsec_token才能获取真实账号数据，请先从Feed列表获取"
        # 仍然写入模拟的账号画像快照
        if db and project_id:
            _save_account_profile(
                db, project_id,
                {"user_id": "", "nickname": "模拟账号"},
                sim["health_score"],
                sim["dimension_scores"],
                sim["growth_trajectory"],
            )
        # AI诊断（基于模拟数据）
        if use_ai:
            sim["ai_diagnosis"] = _ai_account_diagnostician(
                {"nickname": "模拟账号", "fans": 0, "notes_count": 0, "interaction": 0, "desc": ""},
                sim["dimension_scores"],
                sim["health_score"],
                sim["growth_trajectory"],
            )
        return sim

    client = XHSMCPClient()

    try:
        result = client.get_user_profile(user_id=user_id, xsec_token=xsec_token)

        # 检查MCP是否返回了错误
        if isinstance(result, dict) and result.get("isError"):
            error_text = ""
            content = result.get("content", [])
            if isinstance(content, list) and content:
                error_text = str(content[0].get("text", ""))
            raise RuntimeError(f"MCP service error: {error_text[:200]}")

        # 提取用户数据
        user_data: dict[str, Any] = {}
        if isinstance(result, dict):
            user_data = result.get("user") or result
            # 尝试解析content中的JSON
            if not user_data.get("fans") and isinstance(result.get("content"), list):
                import json
                for item in result["content"]:
                    if isinstance(item, dict) and item.get("type") == "text":
                        try:
                            parsed = json.loads(item["text"])
                            if isinstance(parsed, dict):
                                user_data = parsed.get("user") or parsed
                        except Exception:
                            pass

        if not user_data or not user_data.get("fans"):
            sim = _simulate_account_monitor()
            sim["error"] = "MCP返回空数据，可能需要登录"
            return sim

        # 分析真实数据
        dimensions = _analyze_dimensions_from_profile({"user": user_data})
        health_score = int(round(mean(dimensions.values())))
        trajectory = _analyze_growth_trajectory({"user": user_data})
        actions = _generate_priority_actions(dimensions)

        # 竞品差距分析
        engagement_score = dimensions.get("engagement", 60)
        if engagement_score >= 80:
            competitor_gap = "互动率表现优秀，已接近头部水平"
        elif engagement_score >= 65:
            competitor_gap = "互动率中等，与头部竞品仍有差距，建议优化内容钩子"
        else:
            competitor_gap = "互动率偏低，建议聚焦高意图话题并强化行动引导"

        # 写入 AccountProfile 快照
        if db and project_id:
            _save_account_profile(db, project_id, user_data, health_score, dimensions, trajectory)

        output = {
            "health_score": health_score,
            "dimension_scores": dimensions,
            "growth_trajectory": trajectory,
            "priority_actions": actions,
            "competitor_gap": competitor_gap,
            "source": "mcp",
        }

        # AI-AccountDiagnostician 深度诊断
        if use_ai:
            output["ai_diagnosis"] = _ai_account_diagnostician(
                user_data, dimensions, health_score, trajectory
            )

        return output

    except Exception as e:
        sim = _simulate_account_monitor()
        sim["error"] = str(e)
        # 即使MCP失败，也写入模拟的账号画像（用于测试）
        if db and project_id:
            _save_account_profile(
                db, project_id,
                {"user_id": "", "nickname": "模拟账号"},
                sim["health_score"],
                sim["dimension_scores"],
                sim["growth_trajectory"],
            )
        return sim
