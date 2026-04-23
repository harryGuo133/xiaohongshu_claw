#!/usr/bin/env bash
set -euo pipefail

need_images=(
  "mysql:8.4"
  "redis:7-alpine"
  "${XHS_MCP_IMAGE:-xhs-mcp-arm64:local}"
)

echo "[检查] 本地 Docker 镜像是否就绪..."
missing=0
for img in "${need_images[@]}"; do
  if docker image inspect "$img" >/dev/null 2>&1; then
    echo "  - OK: $img"
  else
    echo "  - MISSING: $img"
    missing=1
  fi
done

if [[ "$missing" -eq 1 ]]; then
  cat <<'EOF'

[提示] 存在缺失镜像，启动 compose 前请先处理：
1) 执行 `docker login` 确认具备镜像仓库拉取权限。
2) 或在可联网机器预拉并导出，再导入本机：
   docker pull mysql:8.4
   docker pull redis:7-alpine
   docker save -o base_images.tar mysql:8.4 redis:7-alpine
   # 到目标机器
   docker load -i base_images.tar
3) MCP 镜像 xhs-mcp-arm64:local 需你本地已有，或通过 XHS_MCP_IMAGE 指向可用镜像。
EOF
  exit 1
fi

echo "[检查通过] 镜像齐全，可执行：docker compose -f infra/docker-compose.yml up -d --build"
