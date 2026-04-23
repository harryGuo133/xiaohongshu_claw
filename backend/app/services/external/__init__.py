"""
External Services Module

提供与外部服务的集成：
- DeepSeek AI Gateway
- Tavily Search Client
- XHS MCP Client
"""

from .deepseek_gateway import DeepSeekGateway, call_deepseek_json
from .tavily_client import TavilyClient, search_tavily
from .xhs_mcp_client import XHSMCPClient, get_xhs_mcp_client

__all__ = [
    "DeepSeekGateway",
    "call_deepseek_json",
    "TavilyClient",
    "search_tavily",
    "XHSMCPClient",
    "get_xhs_mcp_client",
]
