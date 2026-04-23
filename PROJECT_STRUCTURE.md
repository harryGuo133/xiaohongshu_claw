# XHS AI Operating System v2 - 完整项目结构

```
xhs-ai-os-v2/
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
│
├── backend/                          # FastAPI 后端
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   │       ├── 20260421_0009_xhs_content_sessions.py
│   │       ├── 20260421_0010_xhs_autopilot_approval_mode.py
│   │       ├── 20260421_0011_xhs_perception_snapshots.py
│   │       ├── 20260421_0012_fix_perception_snapshot_timestamps.py
│   │       └── 20260422_0013_xhs_knowledge_graph_core.py
│   │
│   └── app/
│       ├── __init__.py
│       ├── main.py                   # FastAPI 应用入口
│       ├── settings.py               # 配置管理
│       ├── db.py                     # 数据库连接
│       │
│       ├── models/                   # ORM 模型
│       │   ├── __init__.py
│       │   ├── base.py
│       │   └── entities.py           # 所有数据表模型
│       │
│       ├── schemas.py                # Pydantic 模型（API 契约）
│       │
│       ├── routers/                  # API 路由
│       │   ├── __init__.py
│       │   ├── auth.py
│       │   ├── projects.py
│       │   └── xhs_autopilot.py      # 主业务路由
│       │
│       ├── services/                 # 业务逻辑层
│       │   ├── __init__.py
│       │   │
│       │   ├── # Layer 1: 感知层
│       │   ├── xhs_perception_service.py      # 感知层统一入口
│       │   │   # - FeedScanner
│       │   │   # - SearchProbe
│       │   │   # - TrendRadar
│       │   │   # - AccountMonitor
│       │   │   # - NextTopicAdvisor
│       │   │
│       │   ├── # Layer 2: 智能层
│       │   ├── xhs_intelligence_service.py    # 智能决策
│       │   │   # - TopicIntelligence (话题评分)
│       │   │   # - InsightExtractor (洞察提炼)
│       │   │   # - ViralPatternMatcher (爆款匹配)
│       │   │
│       │   ├── xhs_quality_ai.py              # 角度竞争+质量议会
│       │   │   # - AngleCompetitor (3角度生成)
│       │   │   # - AI Quality Council (5角色评审)
│       │   │
│       │   ├── # Layer 3: 创作层
│       │   ├── xhs_compose_service.py         # 内容创作
│       │   │   # - DraftComposer
│       │   │
│       │   ├── xhs_asset_director.py          # 资产导演
│       │   │   # - CoverConceptDesigner
│       │   │   # - TagTrendAnalyst
│       │   │
│       │   ├── # Layer 4: 执行层
│       │   ├── publishers/
│       │   │   ├── __init__.py
│       │   │   ├── base.py
│       │   │   ├── cdp_publisher.py           # CDP 直连（优先级1）
│       │   │   ├── mcp_publisher.py           # MCP 服务（优先级2）
│       │   │   ├── playwright_publisher.py    # Playwright（优先级3）
│       │   │   └── extension_publisher.py     # 扩展草稿（兜底）
│       │   │
│       │   ├── xhs_comment_orchestrator.py    # 评论管理
│       │   ├── xhs_viral_copy_executor.py     # 爆款复刻
│       │   │
│       │   ├── # Layer 5: 学习层
│       │   ├── xhs_learning_service.py        # 学习飞轮
│       │   │   # - PerformanceAnalyst
│       │   │   # - PatternDistiller
│       │   │   # - PersonaEvolver
│       │   │
│       │   ├── # 核心编排
│       │   ├── xhs_autopilot_pipeline.py      # 主流程编排
│       │   ├── xhs_content_session_service.py # 会话状态机
│       │   │
│       │   ├── # 外部服务
│       │   ├── deepseek_gateway.py            # DeepSeek AI 网关
│       │   ├── tavily_client.py               # Tavily 搜索
│       │   └── xhs_mcp_client.py              # XHS MCP 工具调用
│       │
│       └── worker.py                 # Celery 异步任务
│
├── frontend/                         # React 前端
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx                   # 主界面（中文运营控制台）
│       └── styles.css
│
├── infra/                            # 基础设施
│   └── docker-compose.yml            # 完整编排
│
├── docs/                             # 文档
│   ├── ARCHITECTURE.md               # 架构设计文档
│   ├── API.md                        # API 文档
│   ├── DEPLOYMENT.md                 # 部署指南
│   └── DEVELOPMENT.md                # 开发指南
│
└── scripts/                          # 工具脚本
    ├── init_db.sh
    ├── run_migration.sh
    └── check_health.sh
```

## 技术栈

### 后端
- **框架**: FastAPI 0.115+
- **ORM**: SQLAlchemy 2.0+
- **数据库**: MySQL 8.4 / PostgreSQL 14+
- **缓存**: Redis 7+
- **任务队列**: Celery + Redis
- **AI**: DeepSeek API
- **搜索**: Tavily API

### 前端
- **框架**: React 18 + TypeScript
- **构建**: Vite 5
- **样式**: CSS Modules

### 基础设施
- **容器**: Docker + Docker Compose
- **对象存储**: MinIO (可选)
- **浏览器自动化**: CDP / Playwright

## 核心数据表

### 业务核心表
- `projects` - 项目
- `users` - 用户
- `xhs_autopilot_schedules` - 自动任务
- `xhs_content_sessions` - 内容会话（状态机核心）

### 感知层表
- `xhs_perception_snapshots` - 感知快照（通用）

### 知识图谱表
- `xhs_patterns` - 可复用模式库
- `xhs_topic_records` - 话题历史
- `xhs_comment_insights` - 评论洞察

## 状态机流程

```
CREATED
  ↓
TOPIC_SCORING (AI-1 TopicIntelligence)
  ↓
RESEARCHING (Tavily + SearchProbe + ViralPatternMatcher)
  ↓
STRATEGIZING (InsightExtractor + AngleCompetitor)
  ↓
DRAFTING_REVIEWING (DraftComposer + AI Quality Council)
  ↓
APPROVED
  ↓
ASSET_PREPARING (CoverConceptDesigner + TagTrendAnalyst)
  ↓
PUBLISHING (CDP → MCP → Playwright → Extension)
  ↓
ENGAGING (CommentOrchestrator)
  ↓
MEASURING (PerformanceAnalyst)
  ↓
LEARNED (PatternDistiller + NextTopicAdvisor)
```

## 运营模式

1. **全托管模式** (Full Auto): AI 全程自动执行
2. **半托管模式** (Semi-Auto): 在 APPROVED 状态暂停，人工确认后发布
3. **爆款复刻模式** (Viral Copy): 输入竞品 URL，AI 分析并生成变体
4. **分析模式** (Analysis Only): 只分析不创作

## 部署架构

```
┌─────────────┐
│  Frontend   │ :8080
│  (Nginx)    │
└──────┬──────┘
       │
┌──────▼──────┐
│   Backend   │ :8000
│  (FastAPI)  │
└──┬────┬────┬┘
   │    │    │
   ▼    ▼    ▼
┌────┐┌────┐┌────┐
│MySQL││Redis││MCP │
└────┘└────┘└────┘
```
