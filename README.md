# XHS AI Operating System v2

小红书AI自动运营系统 - 五层架构完整实现

## 🚀 快速开始（Docker环境）

### 启动所有服务

```bash
# 使用便捷脚本（推荐）
./scripts/docker-dev.sh start

# 或直接使用docker compose
cd infra && docker compose up --build -d
```

访问地址：
- **后端API**: http://localhost:8000
- **前端界面**: http://localhost:8080
- **API文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health

### 查看日志

```bash
./scripts/docker-dev.sh logs
```

### 进入容器调试

```bash
./scripts/docker-dev.sh exec
```

详细说明请查看 [Docker实施指南](DOCKER_IMPLEMENTATION_GUIDE.md)

## 📋 当前实施进度

### ✅ Phase 1: 核心架构（已完成）

- ✅ **外部服务网关**
  - DeepSeek AI Gateway（支持JSON mode）
  - Tavily Search Client
  - XHS MCP Client
  
- ✅ **Layer 2 智能层**
  - InsightExtractor（洞察提炼）
  - AngleCompetitor（3角度竞争）
  - ViralPatternMatcher（爆款模式匹配）
  
- ✅ **Layer 3 创作层**
  - DraftComposer（草稿创作）
  - AI Quality Council（5角色质量议会）
  - CoverConceptDesigner（封面设计）
  - TagTrendAnalyst（标签趋势分析）

- ✅ **集成与降级**
  - 主服务已集成新的Layer 2/3模块
  - 支持AI模式和模拟模式自动降级
  - Docker环境配置完成

### 🔄 Phase 2: 数据模型扩展（进行中）

- ⏳ User表（多用户支持）
- ⏳ AccountPersona表（账号人设）
- ⏳ CommentInsight表（评论洞察）
- ⏳ ViralArchive表（爆款归档）
- ⏳ 完整11状态状态机

### 📋 Phase 3-7: 待实施

- Layer 1 感知层真实实现
- Layer 4 执行层真实实现
- Layer 5 学习层完善
- Celery异步任务系统
- 前端运营驾驶舱

## 🏗️ 架构设计

### 五层架构

```
┌─────────────────────────────────────────────────────────┐
│  Layer 5: 学习层 (Learning)                              │
│  PerformanceAnalyst | PatternDistiller | PersonaEvolver │
└─────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────┐
│  Layer 4: 执行层 (Execution)                             │
│  Publishers | CommentOrchestrator | ViralCopyExecutor   │
└─────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────┐
│  Layer 3: 创作层 (Creation)                              │
│  DraftComposer | QualityCouncil | AssetDirector         │
└─────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────┐
│  Layer 2: 智能层 (Intelligence)                          │
│  InsightExtractor | AngleCompetitor | PatternMatcher    │
└─────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────┐
│  Layer 1: 感知层 (Perception)                            │
│  FeedScanner | SearchProbe | TrendRadar | AccountMonitor│
└─────────────────────────────────────────────────────────┘
```

### 状态机（11个状态）

```
CREATED → TOPIC_SCORING → RESEARCHING → STRATEGIZING 
  → DRAFTING → REVIEWING → APPROVED → ASSET_PREPARING 
  → PUBLISHING → PUBLISHED → MEASURING → LEARNED

失败分支：
  → SKIPPED（低潜力）
  → REJECTED（质量不达标）
  → PUBLISH_FAILED（发布失败）
```

## 🛠️ 技术栈

- **后端**: Python 3.11 + FastAPI + SQLAlchemy
- **数据库**: MySQL 8.4 + Redis 7
- **前端**: React + TypeScript + Vite
- **AI服务**: DeepSeek API + Tavily API
- **小红书**: XHS MCP Tools
- **容器**: Docker + Docker Compose

## 📚 文档

- [完整实施计划](IMPLEMENTATION_PLAN.md) - 16-23天实施路线图
- [完整实施指南](COMPLETE_IMPLEMENTATION_GUIDE.md) - 详细代码实施指南
- [Docker实施指南](DOCKER_IMPLEMENTATION_GUIDE.md) - Docker环境开发指南
- [架构蓝图](docs/XHS_AI_OS_V2_BLUEPRINT.md) - v2架构设计
- [架构审计](docs/ARCHITECTURE_AUDIT_2026-04-23.md) - 当前状态审计

## 🧪 测试

### 测试新服务（容器内）

```bash
# 进入容器
./scripts/docker-dev.sh exec

# 测试Layer 2智能层
python -c "
from app.services.layer2_intelligence.insight_extractor import extract_insights
result = extract_insights('小红书运营技巧', {}, use_ai=False)
print('✓ Insight Extractor:', result['condensed_brief'])
"

# 测试Layer 3创作层
python -c "
from app.services.layer3_creation.quality_council import evaluate_quality
result = evaluate_quality('测试', {'title': '测试', 'body': '内容'}, use_ai=False)
print('✓ Quality Council:', result['score'], result['verdict'])
"
```

### 测试API

```bash
# 获取令牌
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/dev-login | jq -r '.access_token')

# 执行智能链路
curl -X POST "http://localhost:8000/api/projects/{project_id}/xhs-autopilot/intelligence/chain/run" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"keyword": "小红书运营", "limit": 10, "use_ai": false}'
```

## 🔧 配置

### 环境变量

复制 `.env.example` 到 `.env` 并配置：

```bash
# AI服务（可选，不配置则使用模拟模式）
DEEPSEEK_API_KEY=your_deepseek_key
TAVILY_API_KEY=your_tavily_key

# 其他配置已在docker-compose.yml中设置
```

## 📊 项目结构

```
backend/app/
├── services/
│   ├── external/              # 外部服务网关 ✅
│   │   ├── deepseek_gateway.py
│   │   ├── tavily_client.py
│   │   └── xhs_mcp_client.py
│   ├── layer1_perception/     # Layer 1: 感知层
│   ├── layer2_intelligence/   # Layer 2: 智能层 ✅
│   │   ├── insight_extractor.py
│   │   ├── angle_competitor.py
│   │   └── viral_pattern_matcher.py
│   ├── layer3_creation/       # Layer 3: 创作层 ✅
│   │   ├── draft_composer.py
│   │   ├── quality_council.py
│   │   ├── cover_concept_designer.py
│   │   └── tag_trend_analyst.py
│   ├── layer4_execution/      # Layer 4: 执行层
│   └── layer5_learning/       # Layer 5: 学习层
├── models.py                  # 数据模型
├── services.py                # 业务逻辑（已集成新服务）
├── main.py                    # API路由
└── settings.py                # 配置管理
```

## 🚦 常用命令

```bash
# 启动所有服务
./scripts/docker-dev.sh start

# 停止所有服务
./scripts/docker-dev.sh stop

# 重启后端
./scripts/docker-dev.sh restart

# 查看日志
./scripts/docker-dev.sh logs

# 进入容器
./scripts/docker-dev.sh exec

# 查看状态
./scripts/docker-dev.sh status

# 重新构建
./scripts/docker-dev.sh rebuild

# 清理所有数据
./scripts/docker-dev.sh clean
```

## 🤝 贡献

当前处于快速开发阶段，欢迎贡献代码和建议。

## 📝 许可

MIT License

---

**重要提示**: 
- 所有开发和测试都应在Docker容器内进行
- 使用 `./scripts/docker-dev.sh` 管理开发环境
- 详细文档请查看 [DOCKER_IMPLEMENTATION_GUIDE.md](DOCKER_IMPLEMENTATION_GUIDE.md)
