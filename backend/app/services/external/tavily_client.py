"""
Tavily Search Client

提供网络搜索和内容提取功能。
"""

import os
from typing import Any, Dict, List, Optional

import requests
from pydantic import BaseModel


class TavilyConfig(BaseModel):
    """Tavily配置"""
    api_key: str
    base_url: str = "https://api.tavily.com"
    max_results: int = 5


class TavilyClient:
    """Tavily搜索客户端"""
    
    def __init__(self, config: Optional[TavilyConfig] = None):
        self.config = config or TavilyConfig(
            api_key=os.getenv("TAVILY_API_KEY", ""),
        )
    
    def search(
        self,
        query: str,
        max_results: Optional[int] = None,
        include_raw_content: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        搜索内容
        
        Args:
            query: 搜索查询
            max_results: 最大结果数
            include_raw_content: 是否包含原始内容
            
        Returns:
            搜索结果列表
        """
        response = requests.post(
            f"{self.config.base_url}/search",
            json={
                "api_key": self.config.api_key,
                "query": query,
                "max_results": max_results or self.config.max_results,
                "include_raw_content": include_raw_content,
            },
            timeout=30,
        )
        response.raise_for_status()
        
        data = response.json()
        return data.get("results", [])


# 全局实例
_client: Optional[TavilyClient] = None


def get_tavily_client() -> TavilyClient:
    """获取Tavily客户端单例"""
    global _client
    if _client is None:
        _client = TavilyClient()
    return _client


def search_tavily(query: str, **kwargs) -> List[Dict[str, Any]]:
    """便捷函数：搜索内容"""
    client = get_tavily_client()
    return client.search(query, **kwargs)
