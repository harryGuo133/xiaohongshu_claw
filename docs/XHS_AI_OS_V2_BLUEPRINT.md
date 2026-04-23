# XHS AI Operating System v2（实现蓝图）

本文件基于你提供的完整历史对话整理，作为当前仓库的架构基准。

## 1. 产品模式

- 全托管（Full Auto）
- 半托管（Semi Auto）
- 爆款复刻（Viral Copy）
- 分析模式（Analysis Only）

## 2. 五层架构

### Layer 1 感知层

- `FeedScanner`
- `SearchProbe`
- `AccountMonitor`
- `TrendRadar`

### Layer 2 智能层

- `TopicIntelligence`
- `InsightExtractor`
- `AngleCompetitor`
- `ViralPatternMatcher`

### Layer 3 创作层

- `DraftComposer`
- `AI Quality Council`（ContentScorer / PersonaCoach / PlatformAuditor / ReaderEmpathy / EngagementPredictor）
- `AssetDirector`（CoverConceptDesigner + TagTrendAnalyst）

### Layer 4 执行层

- `PublisherDispatcher`（MCP/CDP/Playwright/Extension）
- `CommentOrchestrator`
- `ViralCopyExecutor`

### Layer 5 学习层

- `PerformanceAnalyst`
- `PatternDistiller`
- `PersonaEvolver`
- `NextTopicAdvisor`

## 3. 核心状态机（ContentSession）

`CREATED -> TOPIC_SCORING -> RESEARCHING -> STRATEGIZING -> DRAFTING -> REVIEWING -> APPROVED -> ASSET_PREPARING -> PUBLISHING -> PUBLISHED -> MEASURING -> LEARNED`

失败分支：

- `SKIPPED`（低潜力）
- `REJECTED`（质量不达标或人工丢弃）
- `PUBLISH_FAILED`（发布通道失败，可重试）

## 4. 当前仓库中的落地实现（已对齐）

- 感知层：`run_feed_scanner / run_search_probe / run_trend_radar / run_account_monitor`
- 智能层：`_build_insight_bundle / _run_angle_competitor / _match_patterns`
- 创作层：`_compose_short_note / _quality_council / _cover_concept_designer`
- 执行层：`_publish_with_fallback`（含通道降级）
- 学习层：`run_pattern_distiller / run_persona_evolver / run_next_topic_advisor`
- 半托管流程：`APPROVED` 后支持人工发布与人工丢弃

## 5. 数据契约（当前）

- `content_sessions`：会话主状态
- `content_session_state_logs`：状态轨迹
- `content_session_payloads`：`quality/package/publish` 结构化载荷
- `perception_snapshots`：感知快照
- `topic_records`：话题历史
- `patterns`：模式库

## 6. 已提供 API（当前）

- 调度与执行：`/schedules`、`/schedules/{id}/run`
- 会话：`/sessions`、`/sessions/{id}/approve-publish`、`/sessions/{id}/discard`
- 智能链路：`/intelligence/chain/run`
- 感知层：`/perception/*/run`、`/perception/snapshots`
- 学习层：`/learning/pattern-distiller/run`、`/learning/persona-evolver/run`
- 知识图谱：`/knowledge/topic-records`、`/knowledge/patterns`

## 7. 下一阶段建议（严格对齐 v2）

1. 接入真实 DeepSeek 网关与结构化 Prompt（替换当前模拟 AI 输出）。
2. 接入真实 MCP 数据源（list-feeds/search-feeds/get-feed-detail/content-data/comments）。
3. 引入 Celery Beat 触发全托管闭环（自动创建会话与指标回收任务）。
4. 前端升级为运营驾驶舱（多模式入口、会话详情、质量议会分项、知识图谱视图）。
