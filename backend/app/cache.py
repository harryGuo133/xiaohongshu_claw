from __future__ import annotations

import json
from typing import Any

from redis import Redis

from .settings import settings

_redis_client: Redis | None = None


def get_redis() -> Redis | None:
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    try:
        client = Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=1.0, socket_connect_timeout=1.0)
        client.ping()
        _redis_client = client
        return _redis_client
    except Exception:
        return None


def cache_get_json(key: str) -> dict[str, Any] | None:
    client = get_redis()
    if client is None:
        return None
    try:
        raw = client.get(key)
        if not raw:
            return None
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def cache_set_json(key: str, value: dict[str, Any], ttl_sec: int) -> None:
    client = get_redis()
    if client is None:
        return
    try:
        client.setex(key, max(1, int(ttl_sec)), json.dumps(value, ensure_ascii=False))
    except Exception:
        return
