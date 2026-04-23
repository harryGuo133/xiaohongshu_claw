"""
XHS MCP Client - 小红书MCP客户端

封装xiaohongshu-mcp服务的13个工具，提供Python接口。
MCP协议: JSON-RPC 2.0 over HTTP
"""

import os
import time
from typing import Any, Dict, List, Optional

import requests
from pydantic import BaseModel


class XHSMCPConfig(BaseModel):
    """XHS MCP配置"""
    base_url: str = "http://xiaohongshu-mcp:18060"
    timeout: int = 30
    max_retries: int = 3


class XHSMCPClient:
    """小红书MCP客户端 - 使用Streamable HTTP传输"""
    
    def __init__(self, config: Optional[XHSMCPConfig] = None):
        self.config = config or XHSMCPConfig(
            base_url=os.getenv("XHS_MCP_BASE_URL", "http://xiaohongshu-mcp:18060")
        )
        self.mcp_url = f"{self.config.base_url}/mcp"
        self._request_id = 0
        self._session_id: Optional[str] = None
        self._session_initialized = False
        self._http_session = requests.Session()
        self._protocol_version = "2025-06-18"  # 使用最新协议版本
    
    def _ensure_session(self) -> None:
        """确保MCP会话已初始化（Streamable HTTP协议）"""
        if self._session_initialized:
            return
        
        try:
            # Step 1: 发送initialize请求
            self._request_id += 1
            
            headers = {
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json"
            }
            
            response = self._http_session.post(
                self.mcp_url,
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "method": "initialize",
                    "params": {
                        "protocolVersion": self._protocol_version,
                        "capabilities": {},
                        "clientInfo": {
                            "name": "xhs-recovery",
                            "version": "1.0.0"
                        }
                    },
                    "id": self._request_id
                },
                timeout=self.config.timeout
            )
            response.raise_for_status()
            
            # 提取Session ID（如果服务器提供）
            session_id = response.headers.get("Mcp-Session-Id")
            if session_id:
                self._session_id = session_id
            
            result = response.json()
            
            if "error" in result:
                raise RuntimeError(f"MCP initialization failed: {result['error']}")
            
            # Step 2: 发送initialized通知
            notify_headers = {
                "Content-Type": "application/json",
                "MCP-Protocol-Version": self._protocol_version
            }
            if self._session_id:
                notify_headers["Mcp-Session-Id"] = self._session_id
            
            self._http_session.post(
                self.mcp_url,
                headers=notify_headers,
                json={
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                    "params": {}
                },
                timeout=self.config.timeout
            )
            
            self._session_initialized = True
            
        except Exception as e:
            raise RuntimeError(f"MCP session initialization failed: {str(e)}")
    
    def _call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        retry_count: int = 0
    ) -> Dict[str, Any]:
        """
        调用MCP工具（Streamable HTTP协议）
        
        Args:
            tool_name: 工具名称
            arguments: 工具参数
            retry_count: 当前重试次数
            
        Returns:
            工具返回结果
            
        Raises:
            RuntimeError: MCP调用失败
        """
        # 确保会话已初始化
        self._ensure_session()
        
        self._request_id += 1
        
        try:
            # 构建请求头
            headers = {
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
                "MCP-Protocol-Version": self._protocol_version
            }
            
            # 如果有Session ID，必须包含在请求头中
            if self._session_id:
                headers["Mcp-Session-Id"] = self._session_id
            
            response = self._http_session.post(
                self.mcp_url,
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "method": "tools/call",
                    "params": {
                        "name": tool_name,
                        "arguments": arguments
                    },
                    "id": self._request_id
                },
                timeout=self.config.timeout
            )
            response.raise_for_status()
            
            # 检查是否是404（会话过期）
            if response.status_code == 404 and self._session_id:
                # 会话过期，重新初始化
                self._session_initialized = False
                self._session_id = None
                if retry_count < self.config.max_retries:
                    return self._call_tool(tool_name, arguments, retry_count + 1)
                raise RuntimeError("MCP session expired and retry failed")
            
            result = response.json()
            
            # 检查JSON-RPC错误
            if "error" in result:
                error_msg = result["error"].get("message", "Unknown error")
                error_code = result["error"].get("code", -1)
                raise RuntimeError(f"MCP Error [{error_code}]: {error_msg}")
            
            return result.get("result", {})
            
        except requests.exceptions.Timeout:
            if retry_count < self.config.max_retries:
                time.sleep(2 ** retry_count)  # 指数退避
                return self._call_tool(tool_name, arguments, retry_count + 1)
            raise RuntimeError(f"MCP timeout after {self.config.max_retries} retries")
            
        except requests.exceptions.ConnectionError:
            if retry_count < self.config.max_retries:
                time.sleep(2 ** retry_count)
                return self._call_tool(tool_name, arguments, retry_count + 1)
            raise RuntimeError(f"MCP connection failed after {self.config.max_retries} retries")
            
        except Exception as e:
            raise RuntimeError(f"MCP call failed: {str(e)}")
    
    # ==================== 登录相关 ====================
    
    def check_login(self) -> Dict[str, Any]:
        """
        检查登录状态
        
        Returns:
            {
                "is_logged_in": bool,
                "username": str | None,
                "account_info": dict | None
            }
        """
        return self._call_tool("check_login_status", {})
    
    def get_login_qrcode(self) -> Dict[str, Any]:
        """
        获取登录二维码
        
        Returns:
            {
                "success": bool,
                "qrcode_url": str | None,
                "qrcode_data": str | None,
                "error": str | None
            }
        """
        return self._call_tool("get_login_qrcode", {})
    
    def delete_cookies(self) -> Dict[str, Any]:
        """
        删除登录Cookie（退出登录）
        
        Returns:
            {
                "success": bool,
                "error": str | None
            }
        """
        return self._call_tool("delete_cookies", {})
    
    # ==================== 内容发布 ====================
    
    def publish_note(
        self,
        title: str,
        content: str,
        images: List[str],
        tags: Optional[List[str]] = None,
        is_private: bool = False
    ) -> Dict[str, Any]:
        """
        发布图文笔记
        
        Args:
            title: 标题
            content: 正文内容
            images: 图片路径列表（支持HTTP/HTTPS链接或本地绝对路径）
            tags: 标签列表
            is_private: 是否私密发布
            
        Returns:
            {
                "success": bool,
                "note_id": str | None,
                "note_url": str | None,
                "error": str | None
            }
        """
        return self._call_tool("publish_content", {
            "title": title,
            "content": content,
            "images": images,
            "tags": tags or [],
            "is_private": is_private
        })
    
    def publish_video_note(
        self,
        title: str,
        content: str,
        video_path: str,
        cover_image: Optional[str] = None,
        tags: Optional[List[str]] = None,
        is_private: bool = False
    ) -> Dict[str, Any]:
        """
        发布视频笔记
        
        Args:
            title: 标题
            content: 正文内容
            video_path: 视频路径（支持HTTP/HTTPS链接或本地绝对路径）
            cover_image: 封面图片路径（可选）
            tags: 标签列表
            is_private: 是否私密发布
            
        Returns:
            {
                "success": bool,
                "note_id": str | None,
                "note_url": str | None,
                "error": str | None
            }
        """
        args: Dict[str, Any] = {
            "title": title,
            "content": content,
            "video": video_path,
            "tags": tags or [],
            "is_private": is_private
        }
        if cover_image:
            args["cover"] = cover_image
        
        return self._call_tool("publish_with_video", args)
    
    # ==================== 内容搜索 ====================
    
    def search_feeds(
        self,
        keyword: str,
        filters: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        搜索小红书内容（需要已登录）
        
        Args:
            keyword: 搜索关键词
            filters: 筛选选项（可选），支持以下字段：
                - location: 位置距离 (不限|同城|附近)
                - note_type: 笔记类型 (不限|视频|图文)
                - publish_time: 发布时间 (不限|一天内|一周内|半年内)
                - search_scope: 搜索范围 (不限|已看过|未看过|已关注)
                - sort_by: 排序依据 (综合|最新|最多点赞|最多评论|最多收藏)
            
        Returns:
            {
                "success": bool,
                "feeds": [
                    {
                        "note_id": str,
                        "title": str,
                        "desc": str,
                        "type": str,
                        "user": {...},
                        "interact_info": {...}
                    }
                ],
                "total": int,
                "error": str | None
            }
        """
        args: Dict[str, Any] = {"keyword": keyword}
        if filters:
            args["filters"] = filters
        
        return self._call_tool("search_feeds", args)
    
    def list_feeds(
        self,
        feed_type: str = "homefeed_recommend"
    ) -> Dict[str, Any]:
        """
        获取信息流列表
        
        Args:
            feed_type: 信息流类型（当前版本不支持参数，保留用于未来扩展）
            
        Returns:
            {
                "success": bool,
                "feeds": [
                    {
                        "note_id": str,
                        "title": str,
                        "desc": str,
                        "type": str,
                        "user": {...},
                        "interact_info": {...}
                    }
                ],
                "total": int,
                "error": str | None
            }
        """
        # 当前MCP版本不接受任何参数
        return self._call_tool("list_feeds", {})
    
    def get_feed_detail(self, note_id: str) -> Dict[str, Any]:
        """
        获取笔记详情
        
        Args:
            note_id: 笔记ID
            
        Returns:
            {
                "success": bool,
                "note": {
                    "note_id": str,
                    "title": str,
                    "desc": str,
                    "type": str,
                    "user": {...},
                    "interact_info": {
                        "liked_count": int,
                        "collected_count": int,
                        "comment_count": int,
                        "share_count": int
                    },
                    "images": [...],
                    "tags": [...]
                },
                "error": str | None
            }
        """
        return self._call_tool("get_feed_detail", {"note_id": note_id})
    
    # ==================== 内容数据 ====================
    
    def content_data(
        self,
        limit: int = 30,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        获取内容数据（自己发布的笔记数据）
        
        ⚠️ 注意：此工具在当前MCP服务中不可用
        建议使用 user_profile 工具获取用户信息
        
        Args:
            limit: 返回数量限制
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            
        Returns:
            {
                "success": False,
                "error": "Tool not available in current MCP service"
            }
        """
        return {
            "success": False,
            "error": "content_data tool is not available in current MCP service version. Use user_profile instead."
        }
    
    # ==================== 评论管理 ====================
    
    def get_comments(
        self,
        note_id: str,
        limit: int = 50
    ) -> Dict[str, Any]:
        """
        获取评论列表
        
        ⚠️ 注意：此工具在当前MCP服务中不可用
        当前MCP服务仅支持发布评论（post_comment_to_feed）和回复评论（reply_comment_in_feed）
        
        Args:
            note_id: 笔记ID
            limit: 返回数量限制
            
        Returns:
            {
                "success": False,
                "error": "Tool not available in current MCP service"
            }
        """
        return {
            "success": False,
            "error": "get_comments tool is not available in current MCP service version"
        }
    
    def post_comment(
        self,
        note_id: str,
        content: str,
        parent_comment_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        发布评论
        
        Args:
            note_id: 笔记ID
            content: 评论内容
            parent_comment_id: 父评论ID（回复评论时使用）
            
        Returns:
            {
                "success": bool,
                "comment_id": str | None,
                "error": str | None
            }
        """
        args: Dict[str, Any] = {
            "note_id": note_id,
            "content": content
        }
        if parent_comment_id:
            args["parent_comment_id"] = parent_comment_id
        
        return self._call_tool("post_comment_to_feed", args)
    
    def reply_comment(
        self,
        note_id: str,
        comment_id: str,
        content: str
    ) -> Dict[str, Any]:
        """
        回复评论
        
        Args:
            note_id: 笔记ID
            comment_id: 要回复的评论ID
            content: 回复内容
            
        Returns:
            {
                "success": bool,
                "reply_id": str | None,
                "error": str | None
            }
        """
        return self._call_tool("reply_comment_in_feed", {
            "note_id": note_id,
            "comment_id": comment_id,
            "content": content
        })
    
    def delete_comment(
        self,
        note_id: str,
        comment_id: str
    ) -> Dict[str, Any]:
        """
        删除评论
        
        ⚠️ 注意：此工具在当前MCP服务中不可用
        
        Args:
            note_id: 笔记ID
            comment_id: 评论ID
            
        Returns:
            {
                "success": False,
                "error": "Tool not available in current MCP service"
            }
        """
        return {
            "success": False,
            "error": "delete_comment tool is not available in current MCP service version"
        }
    
    # ==================== 互动操作 ====================
    
    def like_note(self, note_id: str) -> Dict[str, Any]:
        """
        点赞笔记
        
        Args:
            note_id: 笔记ID
            
        Returns:
            {
                "success": bool,
                "error": str | None
            }
        """
        return self._call_tool("like_feed", {"note_id": note_id})
    
    def collect_note(
        self,
        note_id: str,
        collection_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        收藏笔记
        
        Args:
            note_id: 笔记ID
            collection_id: 收藏夹ID（可选）
            
        Returns:
            {
                "success": bool,
                "error": str | None
            }
        """
        args: Dict[str, Any] = {"note_id": note_id}
        if collection_id:
            args["collection_id"] = collection_id
        
        return self._call_tool("favorite_feed", args)
    
    # ==================== 用户信息 ====================
    
    def get_user_profile(self, user_id: str, xsec_token: str) -> Dict[str, Any]:
        """
        获取用户资料
        
        Args:
            user_id: 用户ID（从Feed列表获取）
            xsec_token: 访问令牌（从Feed列表的xsecToken字段获取）
            
        Returns:
            {
                "success": bool,
                "user": {
                    "user_id": str,
                    "nickname": str,
                    "avatar": str,
                    "desc": str,
                    "gender": str,
                    "ip_location": str,
                    "follows": int,
                    "fans": int,
                    "interaction": int,
                    "notes_count": int
                },
                "error": str | None
            }
        """
        return self._call_tool("user_profile", {
            "user_id": user_id,
            "xsec_token": xsec_token
        })
    
    # ==================== 用户关系 ====================
    
    def follow_user(self, user_id: str) -> Dict[str, Any]:
        """
        关注用户
        
        ⚠️ 注意：此工具在当前MCP服务中不可用
        
        Args:
            user_id: 用户ID
            
        Returns:
            {
                "success": False,
                "error": "Tool not available in current MCP service"
            }
        """
        return {
            "success": False,
            "error": "follow_user tool is not available in current MCP service version"
        }
    
    def unfollow_user(self, user_id: str) -> Dict[str, Any]:
        """
        取消关注用户
        
        ⚠️ 注意：此工具在当前MCP服务中不可用
        
        Args:
            user_id: 用户ID
            
        Returns:
            {
                "success": False,
                "error": "Tool not available in current MCP service"
            }
        """
        return {
            "success": False,
            "error": "unfollow_user tool is not available in current MCP service version"
        }


# 全局实例
_client: Optional[XHSMCPClient] = None


def get_xhs_mcp_client() -> XHSMCPClient:
    """获取XHS MCP客户端单例"""
    global _client
    if _client is None:
        _client = XHSMCPClient()
    return _client

