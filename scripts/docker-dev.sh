#!/bin/bash
# XHS AI OS v2 - Docker开发环境管理脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
COMPOSE_FILE="$PROJECT_ROOT/infra/docker-compose.yml"

# 颜色输出
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查Docker是否运行
check_docker() {
    if ! docker info > /dev/null 2>&1; then
        log_error "Docker未运行，请先启动Docker"
        exit 1
    fi
    log_info "Docker运行正常"
}

# 构建并启动所有服务
start_all() {
    log_info "构建并启动所有服务..."
    cd "$PROJECT_ROOT/infra"
    docker compose -f docker-compose.yml up --build -d
    log_info "所有服务已启动"
    log_info "后端API: http://localhost:8000"
    log_info "前端界面: http://localhost:8080"
    log_info "API文档: http://localhost:8000/docs"
}

# 停止所有服务
stop_all() {
    log_info "停止所有服务..."
    cd "$PROJECT_ROOT/infra"
    docker compose -f docker-compose.yml down
    log_info "所有服务已停止"
}

# 重启后端服务
restart_backend() {
    log_info "重启后端服务..."
    cd "$PROJECT_ROOT/infra"
    docker compose -f docker-compose.yml restart backend
    log_info "后端服务已重启"
}

# 查看后端日志
logs_backend() {
    cd "$PROJECT_ROOT/infra"
    docker compose -f docker-compose.yml logs -f backend
}

# 查看所有日志
logs_all() {
    cd "$PROJECT_ROOT/infra"
    docker compose -f docker-compose.yml logs -f
}

# 进入后端容器
exec_backend() {
    log_info "进入后端容器..."
    docker exec -it xhs-recovery-backend bash
}

# 运行数据库迁移
migrate() {
    log_info "运行数据库迁移..."
    docker exec -it xhs-recovery-backend python -c "
from app.db import Base, engine
Base.metadata.create_all(bind=engine)
print('✓ 数据库表创建完成')
"
    log_info "迁移完成"
}

# 查看服务状态
status() {
    cd "$PROJECT_ROOT/infra"
    docker compose -f docker-compose.yml ps
}

# 清理所有数据（危险操作）
clean() {
    log_warn "这将删除所有容器和数据卷！"
    read -p "确认继续？(yes/no): " confirm
    if [ "$confirm" = "yes" ]; then
        cd "$PROJECT_ROOT/infra"
        docker compose -f docker-compose.yml down -v
        log_info "清理完成"
    else
        log_info "取消清理"
    fi
}

# 重新构建后端
rebuild_backend() {
    log_info "重新构建后端服务..."
    cd "$PROJECT_ROOT/infra"
    docker compose -f docker-compose.yml build --no-cache backend
    docker compose -f docker-compose.yml up -d backend
    log_info "后端服务重新构建完成"
}

# 显示帮助信息
show_help() {
    cat << EOF
XHS AI OS v2 - Docker开发环境管理

用法: $0 <命令>

命令:
  start           构建并启动所有服务
  stop            停止所有服务
  restart         重启后端服务
  logs            查看后端日志（实时）
  logs-all        查看所有服务日志（实时）
  exec            进入后端容器
  migrate         运行数据库迁移
  status          查看服务状态
  rebuild         重新构建后端服务
  clean           清理所有容器和数据（危险）
  help            显示此帮助信息

示例:
  $0 start        # 启动所有服务
  $0 logs         # 查看后端日志
  $0 exec         # 进入后端容器调试

EOF
}

# 主逻辑
main() {
    check_docker
    
    case "${1:-help}" in
        start)
            start_all
            ;;
        stop)
            stop_all
            ;;
        restart)
            restart_backend
            ;;
        logs)
            logs_backend
            ;;
        logs-all)
            logs_all
            ;;
        exec)
            exec_backend
            ;;
        migrate)
            migrate
            ;;
        status)
            status
            ;;
        rebuild)
            rebuild_backend
            ;;
        clean)
            clean
            ;;
        help|*)
            show_help
            ;;
    esac
}

main "$@"
