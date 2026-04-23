"""
PublisherDispatcher - 发布通道调度器 (Layer 4: 执行层)

按优先级尝试多个发布通道：
1. MCP 通道（最优，需要登录）
2. CDP 通道（备用）
3. Playwright 通道（备用）
4. Extension 通道（兜底草稿）

每个通道失败后自动降级到下一个。
"""

from __future__ import annotations

import logging
import random
from typing import Any

from ..external.xhs_mcp_client import XHSMCPClient

logger = logging.getLogger(__name__)


def _try_mcp_publish(
    title: str,
    body: str,
    tags: list[str],
    images: list[str],
    is_logged_in: bool,
) -> tuple[bool, str, dict[str, Any]]:
    """
    尝试通过MCP发布

    Returns:
        (success, reason, detail)
    """
    if not is_logged_in:
        return False, "MCP未登录", {}

    client = XHSMCPClient()
    try:
        result = client.publish_note(
            title=title,
            content=body,
            images=images or [],
            tags=[t.lstrip("#") for t in tags],
            is_private=False,
        )

        # 检查MCP错误
        if isinstance(result, dict) and result.get("isError"):
            content = result.get("content", [])
            error_text = ""
            if isinstance(content, list) and content:
                error_text = str(content[0].get("text", ""))
            return False, f"MCP发布失败: {error_text[:100]}", {}

        # 检查是否成功
        if isinstance(result, dict):
            note_id = result.get("note_id") or result.get("id")
            note_url = result.get("note_url") or result.get("url")
            if note_id or note_url:
                return True, "MCP发布成功", {
                    "note_id": note_id,
                    "note_url": note_url or f"https://www.xiaohongshu.com/explore/{note_id}",
                }

        return False, "MCP返回数据异常", {}

    except Exception as e:
        return False, f"MCP异常: {str(e)[:100]}", {}


def _try_cdp_publish(
    title: str,
    body: str,
    tags: list[str],
) -> tuple[bool, str, dict[str, Any]]:
    """
    尝试通过CDP发布（模拟）

    实际实现需要接入Chrome DevTools Protocol控制浏览器
    """
    # 模拟CDP发布（70%成功率）
    success = random.random() < 0.70
    if success:
        note_id = f"cdp_{random.randint(100000, 999999)}"
        return True, "CDP发布成功", {
            "note_id": note_id,
            "note_url": f"https://www.xiaohongshu.com/explore/{note_id}",
        }
    return False, "CDP浏览器连接失败", {}


def _try_playwright_publish(
    title: str,
    body: str,
    tags: list[str],
) -> tuple[bool, str, dict[str, Any]]:
    """
    尝试通过Playwright发布（模拟）

    实际实现需要接入Playwright自动化
    """
    # 模拟Playwright发布（60%成功率）
    success = random.random() < 0.60
    if success:
        note_id = f"pw_{random.randint(100000, 999999)}"
        return True, "Playwright发布成功", {
            "note_id": note_id,
            "note_url": f"https://www.xiaohongshu.com/explore/{note_id}",
        }
    return False, "Playwright自动化失败", {}


def _try_extension_publish(
    title: str,
    body: str,
    tags: list[str],
) -> tuple[bool, str, dict[str, Any]]:
    """
    Extension草稿通道（兜底，始终成功）

    将内容保存为草稿，等待人工发布
    """
    draft_id = f"draft_{random.randint(100000, 999999)}"
    return True, "已保存为草稿（Extension通道）", {
        "note_id": draft_id,
        "note_url": None,
        "is_draft": True,
    }


def dispatch_publish(
    project_id: str,
    title: str,
    body: str,
    tags: list[str],
    images: list[str] | None = None,
    strategy: str = "auto",
    is_logged_in: bool = False,
) -> dict[str, Any]:
    """
    发布通道调度器 - 按优先级尝试多个通道

    Args:
        project_id: 项目ID
        title: 标题
        body: 正文
        tags: 标签列表
        images: 图片列表
        strategy: 发布策略 (auto/mcp_only/cdp/playwright/extension)
        is_logged_in: 是否已登录MCP

    Returns:
        {
            "success": bool,
            "channel": str | None,
            "note_id": str | None,
            "note_url": str | None,
            "is_draft": bool,
            "attempts": [{"channel": str, "ok": bool, "reason": str}],
            "error": str | None
        }
    """
    images = images or []
    attempts: list[dict[str, Any]] = []

    # 确定通道顺序
    if strategy == "mcp_only":
        channels = ["mcp"]
    elif strategy == "cdp":
        channels = ["cdp", "playwright", "extension"]
    elif strategy == "playwright":
        channels = ["playwright", "extension"]
    elif strategy == "extension":
        channels = ["extension"]
    else:  # auto
        if is_logged_in:
            channels = ["mcp", "cdp", "playwright", "extension"]
        else:
            channels = ["cdp", "playwright", "extension"]

    for channel in channels:
        logger.info(f"[Publisher] 尝试通道: {channel} (project={project_id[:8]})")

        if channel == "mcp":
            ok, reason, detail = _try_mcp_publish(title, body, tags, images, is_logged_in)
        elif channel == "cdp":
            ok, reason, detail = _try_cdp_publish(title, body, tags)
        elif channel == "playwright":
            ok, reason, detail = _try_playwright_publish(title, body, tags)
        elif channel == "extension":
            ok, reason, detail = _try_extension_publish(title, body, tags)
        else:
            ok, reason, detail = False, f"未知通道: {channel}", {}

        attempts.append({"channel": channel, "ok": ok, "reason": reason})

        if ok:
            logger.info(f"[Publisher] 发布成功: {channel} - {reason}")
            return {
                "success": True,
                "channel": channel,
                "note_id": detail.get("note_id"),
                "note_url": detail.get("note_url"),
                "is_draft": detail.get("is_draft", False),
                "attempts": attempts,
            }

        logger.warning(f"[Publisher] 通道失败: {channel} - {reason}")

    # 所有通道失败
    logger.error(f"[Publisher] 所有通道失败: {attempts}")
    return {
        "success": False,
        "channel": None,
        "note_id": None,
        "note_url": None,
        "is_draft": False,
        "attempts": attempts,
        "error": "所有发布通道均失败",
    }
