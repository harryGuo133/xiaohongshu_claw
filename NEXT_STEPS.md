# 下一步工作指南

**当前状态**: Sprint 1 完成 ✅  
**下一阶段**: Sprint 2 - 接入平台感知（Layer 1）

---

## 🎯 Sprint 2 目标

实现Layer 1感知层，接入xiaohongshu-mcp的13个工具，获取真实平台数据。

---

## 📋 任务清单

### Task 1: 实现XHSMCPClient基础封装 ⏳

**文件**: `backend/app/services/external/xhs_mcp_client.py`

**目标**: 封装MCP JSON-RPC调用，提供Python接口

**实现要点**:
```python
import requests
from typing import Any, Dict, Optional

class XHSMCPClient:
    """小红书MCP客户端"""
    
    def __init__(self, base_url: str = "http://xiaohongshu-mcp:18060"):
        self.mcp_url = f"{base_url}/mcp"
        self._request_id = 0
    
    def _call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用MCP工具"""
        self._request_id += 1
        response = requests.post(
            self.mcp_url,
            json={
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments
                },
                "id": self._request_id
            },
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        
        if "error" in result:
            raise RuntimeError(f"MCP Error: {result['error']}")
        
        return result.get("result", {})
    
    # 13个工具的封装方法
    def check_login(self) -> Dict[str, Any]:
        """检查登录状态"""
        return self._call_tool("check-login", {})
    
    def list_feeds(self, limit: int = 20) -> Dict[str, Any]:
        """获取信息流列表"""
        return self._call_tool("list-feeds", {"limit": limit})
    
    def search_feeds(self, keyword: str, limit: int = 20) -> Dict[str, Any]:
        """搜索小红书内容"""
        return self._call_tool("search-feeds", {
            "keyword": keyword,
            "limit": limit
        })
    
    def get_feed_detail(self, note_id: str) -> Dict[str, Any]:
        """获取笔记详情"""
        return self._call_tool("get-feed-detail", {"note_id": note_id})
    
    def content_data(self, limit: int = 30) -> Dict[str, Any]:
        """获取内容数据"""
        return self._call_tool("content-data", {"limit": limit})
    
    # ... 其他8个工具
```

**验证方式**:
```python
# 在Docker容器内测试
docker compose exec backend python -c "
from app.services.external.xhs_mcp_client import XHSMCPClient

client = XHSMCPClient()
status = client.check_login()
print(f'登录状态: {status}')
"
```

**预计时间**: 2-3小时

---

### Task 2: 实现FeedScanner（信息流扫描器）⏳

**文件**: `backend/app/services/layer1_perception/feed_scanner.py`

**目标**: 扫描小红书信息流，提取热门话题和结构模式

**实现要点**:
```python
from typing import Any, Dict, List
from ..external.xhs_mcp_client import XHSMCPClient

def scan_feeds(limit: int = 20, use_ai: bool = True) -> Dict[str, Any]:
    """
    扫描信息流
    
    Returns:
        {
            "trending_structures": [{"pattern": "数字清单", "frequency": 4}],
            "hot_topics": [{"topic": "话题", "momentum": 85}],
            "feed_insights": "洞察总结"
        }
    """
    client = XHSMCPClient()
    
    try:
        # 调用MCP获取信息流
        feeds = client.list_feeds(limit=limit)
        
        # 分析结构模式
        structures = _analyze_structures(feeds)
        
        # 提取热门话题
        topics = _extract_hot_topics(feeds)
        
        # 生成洞察（可选AI增强）
        insights = _generate_insights(structures, topics, use_ai)
        
        return {
            "trending_structures": structures,
            "hot_topics": topics,
            "feed_insights": insights
        }
    except Exception as e:
        # 降级到模拟模式
        return {
            "trending_structures": [{"pattern": "数字清单", "frequency": 4}],
            "hot_topics": [{"topic": f"热门话题{i}", "momentum": 75} for i in range(3)],
            "feed_insights": "信息流扫描失败，使用模拟数据",
            "error": str(e)
        }

def _analyze_structures(feeds: Dict[str, Any]) -> List[Dict[str, Any]]:
    """分析结构模式"""
    # TODO: 实现标题结构分析
    pass

def _extract_hot_topics(feeds: Dict[str, Any]) -> List[Dict[str, Any]]:
    """提取热门话题"""
    # TODO: 实现话题提取
    pass

def _generate_insights(structures, topics, use_ai: bool) -> str:
    """生成洞察"""
    # TODO: 可选AI增强
    pass
```

**集成到services.py**:
```python
def run_feed_scanner(db: Session, *, project_id: str, limit: int = 10, use_ai: bool = True) -> PerceptionSnapshot:
    from .services.layer1_perception.feed_scanner import scan_feeds
    
    result = scan_feeds(limit=limit, use_ai=use_ai)
    
    return _save_snapshot(
        db,
        project_id=project_id,
        kind="feed_scanner",
        query_text=None,
        input_json={"limit": limit, "use_ai": use_ai},
        output_json=result,
        source="mcp" if "error" not in result else "simulated"
    )
```

**预计时间**: 3-4小时

---

### Task 3: 实现SearchProbe（搜索探针）⏳

**文件**: `backend/app/services/layer1_perception/search_probe.py`

**目标**: 搜索特定关键词，分析话题饱和度和差异化空间

**实现要点**:
```python
from typing import Any, Dict
from ..external.xhs_mcp_client import XHSMCPClient

def probe_search(keyword: str, limit: int = 20, use_ai: bool = True) -> Dict[str, Any]:
    """
    搜索探针
    
    Returns:
        {
            "saturation_level": "low|medium|high",
            "uncovered_angles": ["角度A", "角度B"],
            "audience_pain_points": ["痛点1", "痛点2"],
            "probe_insights": "洞察总结"
        }
    """
    client = XHSMCPClient()
    
    try:
        # 搜索关键词
        search_results = client.search_feeds(keyword=keyword, limit=limit)
        
        # 分析饱和度
        saturation = _analyze_saturation(search_results)
        
        # 识别未覆盖角度
        angles = _identify_uncovered_angles(search_results, use_ai)
        
        # 提取痛点
        pain_points = _extract_pain_points(search_results, use_ai)
        
        # 生成洞察
        insights = _generate_probe_insights(saturation, angles, pain_points)
        
        return {
            "saturation_level": saturation,
            "uncovered_angles": angles,
            "audience_pain_points": pain_points,
            "probe_insights": insights
        }
    except Exception as e:
        # 降级
        return {
            "saturation_level": "medium",
            "uncovered_angles": [f"{keyword}角度A"],
            "audience_pain_points": ["缺少可执行步骤"],
            "probe_insights": f"{keyword}话题仍有差异化空间",
            "error": str(e)
        }
```

**预计时间**: 3-4小时

---

### Task 4: 实现AccountMonitor（账号监控器）⏳

**文件**: `backend/app/services/layer1_perception/account_monitor.py`

**目标**: 监控账号健康度，生成优化建议

**实现要点**:
```python
from typing import Any, Dict
from statistics import mean
from ..external.xhs_mcp_client import XHSMCPClient

def monitor_account(limit: int = 30, use_ai: bool = True) -> Dict[str, Any]:
    """
    账号监控
    
    Returns:
        {
            "health_score": 75,
            "dimension_scores": {
                "positioning": 80,
                "consistency": 75,
                "engagement": 70,
                "brand": 72,
                "sustainability": 78
            },
            "growth_trajectory": "上升|平稳|下滑",
            "priority_actions": ["建议1", "建议2"],
            "competitor_gap": "差距分析"
        }
    """
    client = XHSMCPClient()
    
    try:
        # 获取内容数据
        content_data = client.content_data(limit=limit)
        
        # 分析5个维度
        dimensions = _analyze_dimensions(content_data, use_ai)
        
        # 计算健康分
        health_score = int(round(mean(dimensions.values())))
        
        # 分析增长趋势
        trajectory = _analyze_trajectory(content_data)
        
        # 生成优化建议
        actions = _generate_actions(dimensions, use_ai)
        
        # 竞品差距分析
        gap = _analyze_competitor_gap(content_data, use_ai)
        
        return {
            "health_score": health_score,
            "dimension_scores": dimensions,
            "growth_trajectory": trajectory,
            "priority_actions": actions,
            "competitor_gap": gap
        }
    except Exception as e:
        # 降级
        return {
            "health_score": 70,
            "dimension_scores": {
                "positioning": 70,
                "consistency": 70,
                "engagement": 70,
                "brand": 70,
                "sustainability": 70
            },
            "growth_trajectory": "平稳",
            "priority_actions": ["优化封面统一性"],
            "competitor_gap": "数据获取失败",
            "error": str(e)
        }
```

**预计时间**: 3-4小时

---

### Task 5: 实现TrendRadar（趋势雷达）⏳

**文件**: `backend/app/services/layer1_perception/trend_radar.py`

**目标**: 聚合多源趋势数据，识别hot_now/rising/evergreen话题

**实现要点**:
```python
from typing import Any, Dict, List
from ..external.xhs_mcp_client import XHSMCPClient

def scan_trends(keyword: str, limit: int = 20, use_ai: bool = True) -> Dict[str, Any]:
    """
    趋势雷达
    
    Returns:
        {
            "hot_now": [{"topic": "话题", "score": 90, "window_hours_left": 12}],
            "rising": [{"topic": "话题", "score": 75, "predicted_peak": "12h"}],
            "evergreen": [{"topic": "话题", "consistency_score": 68}],
            "radar_insights": "洞察总结"
        }
    """
    client = XHSMCPClient()
    
    try:
        # 搜索趋势话题
        search_results = client.search_feeds(keyword=keyword, limit=limit)
        
        # 分类话题
        hot_now = _identify_hot_topics(search_results)
        rising = _identify_rising_topics(search_results)
        evergreen = _identify_evergreen_topics(search_results)
        
        # 生成洞察
        insights = _generate_radar_insights(hot_now, rising, evergreen)
        
        return {
            "hot_now": hot_now,
            "rising": rising,
            "evergreen": evergreen,
            "radar_insights": insights
        }
    except Exception as e:
        # 降级
        return {
            "hot_now": [{"topic": f"{keyword}热点", "score": 85, "window_hours_left": 12}],
            "rising": [{"topic": f"{keyword}上升", "score": 70, "predicted_peak": "12h"}],
            "evergreen": [{"topic": f"{keyword}常青", "consistency_score": 68}],
            "radar_insights": f"{keyword}当前有可用窗口期",
            "error": str(e)
        }
```

**预计时间**: 3-4小时

---

## 🧪 测试策略

### 单元测试
```python
# tests/test_xhs_mcp_client.py
def test_check_login():
    client = XHSMCPClient()
    result = client.check_login()
    assert "is_logged_in" in result

def test_list_feeds():
    client = XHSMCPClient()
    result = client.list_feeds(limit=10)
    assert "feeds" in result or "error" in result
```

### 集成测试
```bash
# 在Docker容器内运行完整流程
docker compose exec backend python -c "
from app.db import SessionLocal
from app.services import run_intelligence_chain

db = SessionLocal()
result = run_intelligence_chain(
    db,
    project_id='test-project',
    keyword='小红书运营',
    limit=10,
    use_ai=True
)
print(result)
"
```

---

## 📊 验收标准

### Sprint 2完成标准

- [ ] XHSMCPClient实现13个工具的封装
- [ ] FeedScanner能够获取真实信息流数据
- [ ] SearchProbe能够搜索并分析话题
- [ ] AccountMonitor能够获取账号数据
- [ ] TrendRadar能够识别趋势话题
- [ ] 所有服务都有降级机制（MCP失败时使用模拟数据）
- [ ] 集成测试通过（完整智能链路）
- [ ] 数据保存到PerceptionSnapshot表

---

## 🔧 开发环境

### 启动开发环境
```bash
cd infra
docker compose up -d
```

### 实时查看日志
```bash
docker compose logs -f backend
```

### 进入容器调试
```bash
docker compose exec backend bash
```

### 重建并重启
```bash
docker compose build backend
docker compose up -d backend
```

---

## 📚 参考资料

### MCP协议文档
- GitHub: https://github.com/xpzouying/xiaohongshu-mcp
- Docker Hub: https://hub.docker.com/r/xpzouying/xiaohongshu-mcp

### MCP工具列表
1. check-login - 检查登录状态
2. publish-note - 发布图文笔记
3. search-feeds - 搜索小红书内容
4. list-feeds - 获取信息流列表
5. get-feed-detail - 获取笔记详情
6. content-data - 获取内容数据
7. get-comments - 获取评论列表
8. post-comment - 发布评论
9. delete-comment - 删除评论
10. like-note - 点赞笔记
11. collect-note - 收藏笔记
12. follow-user - 关注用户
13. unfollow-user - 取消关注

### MCP调用示例
```bash
curl -X POST http://localhost:18060/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
      "name": "check-login",
      "arguments": {}
    },
    "id": 1
  }'
```

---

## 🎯 预期成果

完成Sprint 2后，系统将具备：

1. ✅ 真实平台数据获取能力
2. ✅ 信息流扫描和分析
3. ✅ 话题搜索和饱和度分析
4. ✅ 账号健康度监控
5. ✅ 趋势话题识别
6. ✅ 完整的Layer 1感知层

**这将为Sprint 3的学习飞轮提供真实数据基础。**

---

## 💡 开发建议

1. **先实现XHSMCPClient**: 这是所有Layer 1服务的基础
2. **逐个实现感知服务**: 按FeedScanner → SearchProbe → AccountMonitor → TrendRadar顺序
3. **保持降级机制**: 每个服务都要有MCP失败时的模拟数据降级
4. **及时测试**: 每完成一个服务就在Docker容器内测试
5. **记录问题**: 遇到MCP协议问题及时记录，可能需要调整

---

**准备好了吗？让我们开始Sprint 2！** 🚀
