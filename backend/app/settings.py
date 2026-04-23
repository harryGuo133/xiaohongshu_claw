from __future__ import annotations

import os
from pathlib import Path


def sqlite_default_path() -> Path:
    p = Path(__file__).resolve().parents[2] / "data" / "app.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


class Settings:
    def __init__(self) -> None:
        self.database_url = os.getenv("DATABASE_URL", f"sqlite:///{sqlite_default_path()}")
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.xhs_mcp_base_url = os.getenv("XHS_MCP_BASE_URL", "http://xiaohongshu-mcp:18060")
        self.dev_token = os.getenv("DEV_TOKEN", "dev-token")
        self.max_active_schedules = int(os.getenv("XHS_MAX_ACTIVE_SCHEDULES", "10"))
        self.max_fail_streak = int(os.getenv("XHS_MAX_FAIL_STREAK", "3"))


settings = Settings()
