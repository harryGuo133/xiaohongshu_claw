# XHS AI Operating System v2 - 完整实施指南

## 概述

本文档提供完整的代码实施指南，基于你与Claude的对话记录，实现一个五层架构的小红书AI自动运营系统。

## 项目结构（最终状态）

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                      # FastAPI应用入口
│   ├── settings.py                  # 配置管理
│   ├── db.py                        # 数据库连接
│   │
│   ├── models/                      # 数据模型
│   │   ├── __init__.py
│   │   ├── base.py                  # Base模型
│   │   ├── user.py                  # 用户模型
│   │   ├── project.py               # 项目模型
│   │   ├── schedule.py              # 任务调度模型
│   │   ├── session.py               # 内容会话模型
│   │   ├── perception.py            # 感知快照模型
│   │   ├── knowledge.py             # 知识图谱模型
│   │   └── persona.py               # 账号人设模型
│   │
│   ├── schemas/                     # Pydantic模型
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── project.py
│   │   ├── schedule.py
│   │   ├── session.py
│   │   ├── perception.py
│   │   ├── knowledge.py
│   │   └── common.py
│   │
│   ├── routers/                     # API路由
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── projects.py
│   │   ├── schedules.py
│   │   ├── sessions.py
│   │   ├── perception.py
│   │   ├── intelligence.py
│   │   ├── learning.py
│   │   └── knowledge.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   │
│   │   ├── external/                # 外部服务
│   │   │   ├── __init__.py
│   │   │   ├── deepseek_gateway.py  # DeepSeek AI网关
│   │   │   ├── tavily_client.py     # Tavily搜索
│   │   │   └── xhs_mcp_client.py    # XHS MCP工具
│   │   │
│   │   ├── layer1_perception/       # Layer 1: 感知层
│   │   │   ├── __init__.py
│   │   │   ├── feed_scanner.py      # 首页扫描
│   │   │   ├── search_probe.py      # 搜索探测
│   │   │   ├── trend_radar.py       # 趋势雷达
│   │   │   ├── account_monitor.py   # 账号监控
│   │   │   └── perception_service.py # 感知层统一入口
│   │   │
│   │   ├── layer2_intelligence/     # Layer 2: 智能层
│   │   │   ├── __init__.py
│   │   │   ├── topic_intelligence.py    # 话题评分
│   │   │   ├── insight_extractor.py     # 洞察提炼
│   │   │   ├── angle_competitor.py      # 角度竞争
│   │   │   ├── viral_pattern_matcher.py # 爆款匹配
│   │   │   └── intelligence_service.py  # 智能层统一入口
│   │   │
│   │   ├── layer3_creation/         # Layer 3: 创作层
│   │   │   ├── __init__.py
│   │   │   ├── draft_composer.py        # 草稿创作
│   │   │   ├── quality_council.py       # AI质量议会
│   │   │   ├── cover_concept_designer.py # 封面概念
│   │   │   ├── tag_trend_analyst.py     # 标签分析
│   │   │   ├── asset_director.py        # 资产导演
│   │   │   └── creation_service.py      # 创作层统一入口
│   │   │
│   │   ├── layer4_execution/        # Layer 4: 执行层
│   │   │   ├── __init__.py
│   │   │   ├── publishers/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── base.py
│   │   │   │   ├── cdp_publisher.py
│   │   │   │   ├── mcp_publisher.py
│   │   │   │   ├── playwright_publisher.py
│   │   │   │   └── extension_publisher.py
│   │   │   ├── comment_orchestrator.py  # 评论管理
│   │   │   ├── viral_copy_executor.py   # 爆款复刻
│   │   │   └── execution_service.py     # 执行层统一入口
│   │   │
│   │   ├── layer5_learning/         # Layer 5: 学习层
│   │   │   ├── __init__.py
│   │   │   ├── performance_analyst.py   # 效果分析
│   │   │   ├── pattern_distiller.py     # 模式提炼
│   │   │   ├── persona_evolver.py       # 人设进化
│   │   │   ├── next_topic_advisor.py    # 选题顾问
│   │   │   └── learning_service.py      # 学习层统一入口
│   │   │
│   │   ├── core/                    # 核心服务
│   │   │   ├── __init__.py
│   │   │   ├── session_manager.py       # 会话管理
│   │   │   ├── state_machine.py         # 状态机
│   │   │   └── pipeline_orchestrator.py # 流程编排
│   │   │
│   │   └── utils/                   # 工具函数
│   │       ├── __init__.py
│   │       ├── json_helper.py
│   │       ├── text_helper.py
│   │       └── cache_helper.py
│   │
│   └── worker.py                    # Celery异步任务
│
├── alembic/                         # 数据库迁移
│   └── versions/
│
├── requirements.txt
└── Dockerfile
```

## 关键代码实现

由于完整代码超过15,000行，我将提供：
1. 核心架构代码
2. 关键服务的完整实现
3. 数据模型定义
4. API路由定义

你可以选择：
- **选项A**: 我逐个模块为你生成完整代码（需要多轮对话）
- **选项B**: 我生成一个可执行的脚本，自动创建所有文件
- **选项C**: 我提供最关键的10-15个核心文件，你可以基于此扩展

## 立即可用的核心模块

### 1. 外部服务网关

#### DeepSeek Gateway
```python
# backend/app/services/external/deepseek_gateway.py
```
提供结构化AI调用，支持JSON mode输出

#### Tavily Client
```python
# backend/app/services/external/tavily_client.py
```
提供搜索和内容提取

#### XHS MCP Client
```python
# backend/app/services/external/xhs_mcp_client.py
```
调用小红书MCP工具

### 2. 核心状态机

#### State Machine
```python
# backend/app/services/core/state_machine.py
```
管理11个状态的转换逻辑

#### Session Manager
```python
# backend/app/services/core/session_manager.py
```
会话生命周期管理

### 3. 主流程编排

#### Pipeline Orchestrator
```python
# backend/app/services/core/pipeline_orchestrator.py
```
编排完整的内容生产流程

## 数据库迁移

需要创建的迁移文件：
1. `001_create_users_table.py`
2. `002_create_projects_table.py`
3. `003_create_schedules_table.py`
4. `004_create_sessions_table.py`
5. `005_create_perception_snapshots_table.py`
6. `006_create_knowledge_graph_tables.py`
7. `007_create_account_persona_table.py`
8. `008_create_comment_insights_table.py`

## 前端实现

### 核心页面
1. **运营驾驶舱** (`frontend/src/pages/Dashboard.tsx`)
2. **任务管理** (`frontend/src/pages/Schedules.tsx`)
3. **会话详情** (`frontend/src/pages/SessionDetail.tsx`)
4. **知识图谱** (`frontend/src/pages/Knowledge.tsx`)
5. **爆款复刻** (`frontend/src/pages/ViralCopy.tsx`)

## Docker Compose配置

完整的服务编排：
- MySQL 8.4
- Redis 7
- XHS MCP Service
- Backend (FastAPI)
- Frontend (React)
- Celery Worker
- Celery Beat

## 环境变量配置

```env
# .env
DATABASE_URL=mysql+pymysql://user:pass@mysql:3306/xhs_ops
REDIS_URL=redis://redis:6379/0
XHS_MCP_BASE_URL=http://xiaohongshu-mcp:18060
DEEPSEEK_API_KEY=your_deepseek_key
TAVILY_API_KEY=your_tavily_key
DEV_TOKEN=dev-token-for-testing
XHS_MAX_ACTIVE_SCHEDULES=10
XHS_MAX_FAIL_STREAK=3
```

## 下一步

请告诉我你希望：
1. 我从哪个模块开始生成完整代码？
2. 你更倾向于哪种方式（逐个生成 vs 批量脚本）？
3. 是否有特定的功能模块你想优先看到？

我建议的优先级：
1. **外部服务网关**（DeepSeek, Tavily, XHS MCP）- 这是基础
2. **核心状态机和会话管理** - 这是骨架
3. **Layer 2智能层** - 这是大脑
4. **Layer 3创作层** - 这是手
5. **其他层和前端** - 这是完善

准备好开始了吗？
