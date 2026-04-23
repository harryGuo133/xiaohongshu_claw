# XHS AI OS v2 - Docker环境实施指南

## 快速开始

### 1. 启动所有服务

```bash
# 方式1：使用便捷脚本（推荐）
./scripts/docker-dev.sh start

# 方式2：直接使用docker compose
cd infra
docker compose up --build -d
```

启动后可访问：
- **后端API**: http://localhost:8000
- **前端界面**: http://localhost:8080  
- **API文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health

### 2. 查看服务状态

```bash
./scripts/docker-dev.sh status
```

### 3. 查看日志

```bash
# 查看后端日志
./scripts/docker-dev.sh logs

# 查看所有服务日志
./scripts/docker-dev.sh logs-all
```

## 开发工作流

### 在容器内开发

#### 方式1：进入容器执行命令

```bash
# 进入后端容器
./scripts/docker-dev.sh exec

# 在容器内执行Python脚本
python -c "from app.services.external.deepseek_gateway import get_deepseek_gateway; print('OK')"

# 在容器内测试新服务
python -c "
from app.services.layer2_intelligence.insight_extractor import extract_insights
result = extract_insights('小红书运营技巧', {}, use_ai=False)
print(result)
"
```

#### 方式2：通过docker exec执行

```bash
# 测试Layer 2服务
docker exec xhs-recovery-backend python -c "
from app.services.layer2_intelligence.insight_extractor import extract_insights
result = extract_insights('小红书运营', {}, use_ai=False)
print('✓ Layer 2 Insight Extractor:', result['condensed_brief'])
"

# 测试Layer 3服务
docker exec xhs-recovery-backend python -c "
from app.services.layer3_creation.quality_council import evaluate_quality
result = evaluate_quality('测试话题', {'title': '测试', 'body': '测试内容'}, use_ai=False)
print('✓ Layer 3 Quality Council:', result['score'], result['verdict'])
"
```

### 代码修改后重启

```bash
# 重启后端服务（代码已通过volume挂载，修改后自动生效）
./scripts/docker-dev.sh restart

# 如果需要重新构建（添加了新依赖）
./scripts/docker-dev.sh rebuild
```

## 当前实施进度

### ✅ 已完成（Phase 1）

1. **外部服务网关**
   - ✅ `services/external/deepseek_gateway.py` - DeepSeek AI调用
   - ✅ `services/external/tavily_client.py` - Tavily搜索
   - ✅ `services/external/xhs_mcp_client.py` - XHS MCP工具

2. **Layer 2 智能层**
   - ✅ `services/layer2_intelligence/insight_extractor.py` - 洞察提炼
   - ✅ `services/layer2_intelligence/angle_competitor.py` - 角度竞争
   - ✅ `services/layer2_intelligence/viral_pattern_matcher.py` - 模式匹配

3. **Layer 3 创作层**
   - ✅ `services/layer3_creation/draft_composer.py` - 草稿创作
   - ✅ `services/layer3_creation/quality_council.py` - 5角色质量议会
   - ✅ `services/layer3_creation/cover_concept_designer.py` - 封面设计
   - ✅ `services/layer3_creation/tag_trend_analyst.py` - 标签分析

4. **集成到主服务**
   - ✅ 更新 `services.py` 使用新的Layer 2/3服务
   - ✅ 支持AI模式和模拟模式自动降级

### 🔄 进行中（Phase 2）

5. **数据模型扩展**
   - ⏳ 添加User表
   - ⏳ 添加AccountPersona表
   - ⏳ 添加CommentInsight表
   - ⏳ 添加ViralArchive表

6. **完整状态机**
   - ⏳ 实现11状态转换
   - ⏳ 状态历史追踪增强

### 📋 待实施（Phase 3-7）

7. **Layer 1 感知层真实实现**
8. **Layer 4 执行层真实实现**
9. **Layer 5 学习层完善**
10. **异步任务系统（Celery）**
11. **前端运营驾驶舱**

## 测试新功能

### 测试AI服务（需要配置API Key）

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑.env文件，添加：
# DEEPSEEK_API_KEY=your_key_here
# TAVILY_API_KEY=your_key_here

# 2. 重启服务
./scripts/docker-dev.sh stop
./scripts/docker-dev.sh start

# 3. 测试AI调用
docker exec xhs-recovery-backend python -c "
from app.services.layer2_intelligence.insight_extractor import extract_insights
result = extract_insights('小红书爆款技巧', {}, use_ai=True)
print('AI洞察:', result)
"
```

### 测试API端点

```bash
# 获取访问令牌
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/dev-login | jq -r '.access_token')

# 测试智能链路（会使用新的Layer 2/3服务）
curl -X POST "http://localhost:8000/api/projects/{project_id}/xhs-autopilot/intelligence/chain/run" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"keyword": "小红书运营", "limit": 10, "use_ai": false}'

# 手动执行任务（会触发完整的创作流程）
curl -X POST "http://localhost:8000/api/projects/{project_id}/xhs-autopilot/schedules/{schedule_id}/run" \
  -H "Authorization: Bearer $TOKEN"
```

## 数据库管理

### 查看数据库

```bash
# 进入MySQL容器
docker exec -it xhs-recovery-mysql mysql -uxhs -pxhs xhs_ops

# 查看表结构
SHOW TABLES;
DESC content_sessions;
DESC patterns;
```

### 备份数据

```bash
# 导出数据库
docker exec xhs-recovery-mysql mysqldump -uxhs -pxhs xhs_ops > backup.sql

# 恢复数据库
docker exec -i xhs-recovery-mysql mysql -uxhs -pxhs xhs_ops < backup.sql
```

## 故障排查

### 服务无法启动

```bash
# 查看详细日志
docker compose -f infra/docker-compose.yml logs backend

# 检查容器状态
docker ps -a | grep xhs-recovery

# 重新构建
./scripts/docker-dev.sh rebuild
```

### 数据库连接失败

```bash
# 检查MySQL健康状态
docker exec xhs-recovery-mysql mysqladmin ping -h 127.0.0.1 -uxhs -pxhs

# 查看MySQL日志
docker logs xhs-recovery-mysql
```

### 代码修改不生效

```bash
# 确认volume挂载
docker inspect xhs-recovery-backend | grep Mounts -A 20

# 如果需要，重新构建
./scripts/docker-dev.sh rebuild
```

## 性能优化

### 开发模式 vs 生产模式

当前配置为开发模式，生产环境建议：

1. 使用Gunicorn替代Uvicorn
2. 添加Nginx反向代理
3. 启用Redis持久化
4. 配置MySQL主从复制
5. 添加Celery Worker和Beat

## 下一步计划

1. **立即可做**：在容器内测试所有新服务
2. **本周完成**：扩展数据模型，实现完整状态机
3. **下周完成**：Layer 4执行层和Layer 5学习层
4. **两周后**：前端运营驾驶舱

## 常用命令速查

```bash
# 启动
./scripts/docker-dev.sh start

# 停止
./scripts/docker-dev.sh stop

# 重启后端
./scripts/docker-dev.sh restart

# 查看日志
./scripts/docker-dev.sh logs

# 进入容器
./scripts/docker-dev.sh exec

# 查看状态
./scripts/docker-dev.sh status

# 清理所有数据
./scripts/docker-dev.sh clean
```

## 技术栈

- **后端**: Python 3.11 + FastAPI + SQLAlchemy
- **数据库**: MySQL 8.4 + Redis 7
- **前端**: React + TypeScript + Vite
- **容器**: Docker + Docker Compose
- **AI服务**: DeepSeek API + Tavily API
- **小红书**: XHS MCP Tools

---

**注意**: 所有开发和测试都应在Docker容器内进行，避免本地环境污染。
