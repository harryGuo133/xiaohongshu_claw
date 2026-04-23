# XHS AI Operating System v2 - 实施计划

## 当前状态分析

### 已有功能（恢复版）
- ✅ 基础项目/任务/会话管理
- ✅ 简化的状态机（CREATED → LEARNED）
- ✅ 模拟的感知层（FeedScanner, SearchProbe, TrendRadar, AccountMonitor）
- ✅ 简化的智能层（TopicIntelligence, 基础模式匹配）
- ✅ 简化的创作层（DraftComposer, 基础质量评分）
- ✅ 模拟的发布层（多通道降级）
- ✅ 简化的学习层（PatternDistiller, PersonaEvolver）
- ✅ 知识图谱基础表（TopicRecord, Pattern）

### 缺失功能（需要补全）

#### 1. 数据模型扩展
- ❌ User 表（多用户支持）
- ❌ AccountPersona 表（账号人设）
- ❌ CommentInsight 表（评论洞察）
- ❌ ViralArchive 表（爆款归档）
- ❌ ContentSession 扩展字段（完整状态机支持）

#### 2. Layer 2 智能层完整实现
- ❌ InsightExtractor（独立AI洞察提炼）
- ❌ AngleCompetitor（3角度生成+CTR预测）
- ❌ ViralPatternMatcher（真实模式匹配逻辑）

#### 3. Layer 3 创作层完整实现
- ❌ AI Quality Council（5角色并行评审）
- ❌ CoverConceptDesigner（封面概念生成）
- ❌ TagTrendAnalyst（标签趋势分析）
- ❌ AssetDirector（完整资产编排）

#### 4. Layer 4 执行层完整实现
- ❌ CDP Publisher（真实实现）
- ❌ MCP Publisher（真实实现）
- ❌ Playwright Publisher（真实实现）
- ❌ CommentOrchestrator（评论管理）
- ❌ ViralCopyExecutor（爆款复刻）

#### 5. Layer 5 学习层完整实现
- ❌ PerformanceAnalyst（效果复盘）
- ❌ 学习飞轮闭合（NextTopicAdvisor → Schedule）

#### 6. 外部服务集成
- ❌ DeepSeek Gateway（真实AI调用）
- ❌ Tavily Client（真实搜索）
- ❌ XHS MCP Client（真实MCP工具调用）

#### 7. 异步任务系统
- ❌ Celery Worker
- ❌ Celery Beat（定时任务）
- ❌ 任务队列管理

#### 8. 前端完整实现
- ❌ 运营驾驶舱（多模式入口）
- ❌ 会话详情页（状态机可视化）
- ❌ 质量议会详情（5角色评分）
- ❌ 知识图谱可视化
- ❌ 爆款复刻入口
- ❌ 分析报告页

## 实施阶段

### Phase 1: 核心架构重构（优先级：P0）
**目标**: 建立完整的五层架构骨架

1. **重构项目结构**
   - 创建分层的service目录结构
   - 分离各层服务模块
   - 建立清晰的依赖关系

2. **扩展数据模型**
   - 添加User表
   - 添加AccountPersona表
   - 扩展ContentSession字段
   - 添加CommentInsight表
   - 添加ViralArchive表

3. **完善状态机**
   - 实现完整的11个状态
   - 状态转换逻辑
   - 状态历史追踪

4. **外部服务网关**
   - DeepSeek Gateway（结构化输出）
   - Tavily Client（搜索）
   - XHS MCP Client（平台工具）

**预计时间**: 2-3天

### Phase 2: Layer 2 & Layer 3 完整实现（优先级：P0）
**目标**: 实现核心AI决策和创作能力

1. **Layer 2 智能层**
   - InsightExtractor（AI洞察提炼）
   - AngleCompetitor（3角度竞争）
   - ViralPatternMatcher（模式匹配）

2. **Layer 3 创作层**
   - AI Quality Council（5角色评审）
   - CoverConceptDesigner（封面概念）
   - TagTrendAnalyst（标签分析）
   - AssetDirector（资产编排）

3. **主流程编排**
   - 重构autopilot_pipeline
   - 接入新的AI服务
   - 完整状态流转

**预计时间**: 3-4天

### Phase 3: Layer 4 执行层实现（优先级：P1）
**目标**: 实现真实的发布和互动能力

1. **发布器实现**
   - CDP Publisher
   - MCP Publisher
   - Playwright Publisher
   - Extension Publisher

2. **评论管理**
   - CommentOrchestrator
   - 评论分类
   - AI回复生成
   - 节奏控制

3. **爆款复刻**
   - ViralCopyExecutor
   - 内容提取
   - AI深度解析
   - 变体生成

**预计时间**: 3-4天

### Phase 4: Layer 5 学习层完善（优先级：P1）
**目标**: 建立完整的学习飞轮

1. **效果分析**
   - PerformanceAnalyst
   - 多时间点采样
   - 归因分析

2. **模式提炼**
   - PatternDistiller增强
   - 模式有效性验证
   - 模式废弃机制

3. **飞轮闭合**
   - NextTopicAdvisor → TopicRecord
   - NextTopicAdvisor → Schedule
   - 自动化反馈循环

**预计时间**: 2-3天

### Phase 5: 异步任务系统（优先级：P1）
**目标**: 实现后台自动化运行

1. **Celery集成**
   - Worker配置
   - Beat定时任务
   - 任务队列

2. **定时任务**
   - 定时执行Schedule
   - 定时采集指标
   - 定时运行学习任务

**预计时间**: 1-2天

### Phase 6: 前端完整实现（优先级：P2）
**目标**: 提供完整的运营控制台

1. **核心页面**
   - 运营驾驶舱
   - 任务管理（增强）
   - 会话详情
   - 知识图谱

2. **高级功能**
   - 爆款复刻入口
   - 分析报告
   - 多模式切换

**预计时间**: 3-4天

### Phase 7: 测试与优化（优先级：P2）
**目标**: 确保系统稳定性

1. **单元测试**
2. **集成测试**
3. **性能优化**
4. **文档完善**

**预计时间**: 2-3天

## 总预计时间
**16-23天**（约3-4周）

## 立即开始的任务

### 今天完成（Day 1）
1. ✅ 项目结构重构
2. ✅ 数据模型扩展
3. ✅ 外部服务网关骨架
4. ⏳ Layer 2 核心服务实现

### 明天完成（Day 2）
1. Layer 3 核心服务实现
2. 主流程编排重构
3. 状态机完善

## 技术债务修复（对话记录中提到的Bug）

### Critical Bugs（立即修复）
1. ✅ related_patterns JSONB 缺 flag_modified（3处）
2. ✅ transition_content_session 缺 try/except
3. ✅ worker.py 飞轮末端断路
4. ✅ save_perception_snapshot 缺异常处理

### High Priority Bugs
1. ✅ select_five_tags 未使用KG数据
2. ✅ CDP Publisher 图片下载无降级
3. ✅ 缺少Pydantic Schema定义

## 下一步行动

我将按照以下顺序开始实施：

1. **立即开始**: 重构项目结构，创建完整的service层架构
2. **然后**: 实现外部服务网关（DeepSeek, Tavily, XHS MCP）
3. **接着**: 实现Layer 2和Layer 3的核心AI服务
4. **最后**: 逐步完善其他层和前端

准备好开始了吗？
