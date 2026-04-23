# XHS AI Operating System 架构一致性审计（2026-04-23）

> 审计基线：你提供的 `XHS AI Operating System — 完整架构设计 v2`  
> 审计对象：当前恢复版代码（`backend/app/*`, `frontend/src/App.tsx`）

## 结论（先说结果）

- **是否完全一致：否（FAIL）**
- **当前状态：恢复版可运行骨架（任务/会话/状态/登录）已具备，离目标架构仍有明显功能缺口。**

---

## 一、分层对齐审计（Layer 1~5）

### Layer 1 感知层（FeedScanner/SearchProbe/TrendRadar/AccountMonitor）

- FeedScanner：**FAIL**
- SearchProbe：**FAIL**
- TrendRadar：**FAIL**
- AccountMonitor：**FAIL**
- 现状说明：当前仅有任务执行模拟，不包含真实感知层服务与快照表。

### Layer 2 智能层（TopicIntelligence/InsightExtractor/AngleCompetitor/ViralPatternMatcher）

- TopicIntelligence：**FAIL**
- InsightExtractor：**FAIL**
- AngleCompetitor：**FAIL**
- ViralPatternMatcher：**FAIL**
- 现状说明：暂无独立智能层服务，执行时只做随机潜力分/质量分模拟。

### Layer 3 创作层（DraftComposer/AI Quality Council/AssetDirector）

- DraftComposer：**FAIL**
- AI Quality Council：**FAIL**
- AssetDirector：**FAIL**
- 现状说明：当前没有真实撰文/多角色质检/封面与标签导演流程。

### Layer 4 执行层（PublisherDispatcher/CommentOrchestrator/ViralCopyExecutor）

- PublisherDispatcher（MCP→CDP→Playwright→Extension）：**PARTIAL**
- CommentOrchestrator：**FAIL**
- ViralCopyExecutor：**FAIL**
- 现状说明：状态接口中保留了发布器可用性表达，但没有真实发布与评论运营执行器。

### Layer 5 学习层（PerformanceAnalyst/PatternDistiller/PersonaEvolver/NextTopicAdvisor）

- PerformanceAnalyst：**FAIL**
- PatternDistiller：**FAIL**
- PersonaEvolver：**FAIL**
- NextTopicAdvisor：**FAIL**
- 现状说明：没有学习层任务与知识回流逻辑。

---

## 二、Knowledge Graph 对齐

- AccountProfile：**FAIL**
- PatternLibrary：**FAIL**
- TopicHistory：**FAIL**
- ViralArchive：**FAIL**
- CommentInsights：**FAIL**
- 现状说明：当前数据库仅有 `projects / autopilot_schedules / content_sessions` 三张核心恢复表。

---

## 三、ContentSession 状态机对齐

目标状态机：  
`CREATED → TOPIC_SCORING → RESEARCHING → STRATEGIZING → DRAFTING/REVIEWING → ASSET_PREPARING → PUBLISHING → ENGAGING → MEASURING → LEARNED`

当前实现：  
- 成功路径：`CREATED -> LEARNED`（模拟）
- 失败路径：`CREATED -> REJECTED`（质量门模拟）

结论：**FAIL**

---

## 四、部署架构对齐（Docker）

当前 compose（`infra/docker-compose.yml`）已对齐以下部署组件：

- MySQL：**PASS（已定义）**
- Redis：**PASS（已定义）**
- Xiaohongshu MCP：**PASS（已定义，可替换镜像）**
- Backend：**PASS（已定义）**
- Frontend：**PASS（已定义）**

说明：运行仍依赖本机能拉取基础镜像或提前导入镜像。

---

## 五、业务逻辑审计（恢复版）

已满足（恢复版合理性）：

1. 活跃任务上限控制（默认<=10）。  
2. 质量门失败自动停止当前链路。  
3. 连续失败自动暂停任务（默认3次）。  
4. 会话分页（10条/页）。  
5. 登录态可落 Redis 缓存（配置可用时）。

仍不满足（与你原架构的关键差距）：

1. 没有真实“感知→智能→创作→执行→学习”串联。  
2. 没有 AI Council 多角色评分与修订循环。  
3. 没有知识图谱写入与学习飞轮闭环。  
4. 没有真实 MCP 发布/评论管理执行。  
5. 前端缺少完整运营驾驶舱（当前是恢复版简化控制台）。

---

## 六、建议实施顺序（对齐你原 Sprint 规划）

1. S1：先补状态机 + Quality Council（最小闭环）。  
2. S2：接入 Perception（FeedScanner/SearchProbe/TrendRadar）。  
3. S3：补 Learning + KG 基础表与回流。  
4. S4：补 CommentOrchestrator + ViralCopyExecutor。  

> 备注：当前恢复版适合作为“可运行起点”，不应直接视为“已完全对齐 v2 架构”。
