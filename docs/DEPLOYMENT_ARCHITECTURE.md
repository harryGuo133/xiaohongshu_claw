# 本地 Docker 部署架构（恢复版）

## 服务拓扑

- `frontend`（80 -> 8080）
  - 运营控制台（中文 UI）
  - 调用 `backend` API

- `backend`（8000 -> 8000）
  - FastAPI 业务服务
  - 连接 `mysql`（主存储）
  - 连接 `redis`（缓存）
  - 对接 `xiaohongshu-mcp`（登录/发布通道）

- `mysql`（3306 -> 3306）
  - 主数据：项目、任务、会话

- `redis`（6379 -> 6379）
  - 登录态缓存（可扩展为队列与速率限制缓存）

- `xiaohongshu-mcp`（18060 -> 18060）
  - 小红书通道服务（镜像可配置 `XHS_MCP_IMAGE`）

---

## 数据流（当前恢复版）

1. 前端创建任务 -> `backend` 写 `autopilot_schedules`
2. 前端执行任务 -> `backend` 创建 `content_sessions`
3. 登录状态 -> 先读 Redis 缓存，必要时走 MCP（恢复版为轻量实现）
4. 状态页返回发布器策略（MCP 优先，其他通道备用）

---

## 关键环境变量

- `DATABASE_URL`：`mysql+pymysql://xhs:xhs@mysql:3306/xhs_ops?charset=utf8mb4`
- `REDIS_URL`：`redis://redis:6379/0`
- `XHS_MCP_BASE_URL`：`http://xiaohongshu-mcp:18060`
- `DEV_TOKEN`：开发登录 token
- `XHS_MAX_ACTIVE_SCHEDULES`：任务上限（默认 10）
- `XHS_MAX_FAIL_STREAK`：连续失败自动暂停阈值（默认 3）

---

## 启动命令

```bash
docker compose -f infra/docker-compose.yml up -d --build
```

## 健康检查

```bash
curl http://localhost:8000/health
curl http://localhost:18060/health
```
