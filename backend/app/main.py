from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Annotated
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Base, engine, get_db
from .models import AutopilotSchedule, ContentSession, Project
from .schemas import (
    AutopilotStatusRead,
    DevLoginResponse,
    PatternRead,
    PerceptionRunRequest,
    PerceptionSnapshotRead,
    ProjectRead,
    ScheduleCreate,
    ScheduleRead,
    ScheduleUpdate,
    SessionRead,
    TopicRecordRead,
)
from .services import (
    discard_approved_session,
    get_login_state,
    list_patterns,
    list_snapshots,
    list_topic_records,
    pattern_to_dict,
    perception_snapshot_to_dict,
    run_account_monitor,
    run_feed_scanner,
    run_intelligence_chain,
    run_next_topic_advisor,
    run_pattern_distiller,
    run_persona_evolver,
    run_schedule_once,
    run_search_probe,
    run_topic_intelligence_queue,
    run_trend_radar,
    publish_approved_session,
    schedule_to_dict,
    session_to_dict,
    set_login_state,
    topic_record_to_dict,
)
from .settings import settings

app = FastAPI(title="XHS AI Operating System", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── WebSocket 实时推送 ────────────────────────────────────────────────────────

import asyncio
from fastapi import WebSocket, WebSocketDisconnect
from typing import Set

_ws_clients: Set[WebSocket] = set()


@app.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    """WebSocket 实时事件推送（替换前端轮询）"""
    await websocket.accept()
    _ws_clients.add(websocket)
    try:
        while True:
            # 保持连接，等待客户端消息（心跳）
            data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            if data == "ping":
                await websocket.send_text("pong")
    except (WebSocketDisconnect, asyncio.TimeoutError, Exception):
        pass
    finally:
        _ws_clients.discard(websocket)


async def _broadcast_event(event_type: str, data: dict) -> None:
    """广播事件到所有 WebSocket 客户端"""
    import json
    if not _ws_clients:
        return
    message = json.dumps({"type": event_type, "data": data}, ensure_ascii=False, default=str)
    dead = set()
    for ws in list(_ws_clients):
        try:
            await ws.send_text(message)
        except Exception:
            dead.add(ws)
    _ws_clients.difference_update(dead)



def _probe_mcp_health() -> tuple[bool | None, str | None]:
    base = (settings.xhs_mcp_base_url or "").rstrip("/")
    if not base:
        return None, None
    try:
        req = Request(f"{base}/health", method="GET")
        with urlopen(req, timeout=1.2) as resp:
            text = resp.read().decode("utf-8", errors="ignore")
        data = json.loads(text)
        if isinstance(data, dict):
            payload = data.get("data") if isinstance(data.get("data"), dict) else data
            if isinstance(payload, dict):
                account = payload.get("account")
                username = str(account) if isinstance(account, str) and account.strip() else None
                return True, username
        return True, None
    except (URLError, TimeoutError, OSError, ValueError):
        return False, None


def _commit_or_500(db: Session, message: str) -> None:
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail={"code": "DB_COMMIT_FAILED", "message": message})


def _ensure_project(db: Session, project_id: str) -> Project:
    row = db.get(Project, project_id)
    if not row:
        raise HTTPException(status_code=404, detail={"code": "PROJECT_NOT_FOUND", "message": "项目不存在"})
    return row


def _ensure_db() -> None:
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        has_project = db.execute(select(Project).limit(1)).scalars().first()
        if has_project:
            return
        p = Project(name="默认项目", description="恢复版默认项目", status="active")
        db.add(p)
        db.flush()
        for idx in range(1, 3):
            db.add(
                AutopilotSchedule(
                    project_id=p.id,
                    name=f"默认任务{idx}",
                    topic=f"小红书运营恢复主题{idx}",
                    enabled=True,
                    interval_hours=24,
                    min_quality_score=70,
                    approval_mode="auto",
                    publisher_strategy="auto",
                    use_ai=True,
                    next_run_at=datetime.now(timezone.utc) + timedelta(hours=idx),
                )
            )
        db.commit()


@app.on_event("startup")
def on_startup() -> None:
    _ensure_db()


def require_auth(authorization: Annotated[str | None, Header()] = None) -> str:
    if authorization != f"Bearer {settings.dev_token}":
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "请先登录"})
    return "dev-user"


@app.post("/api/auth/dev-login", response_model=DevLoginResponse)
def dev_login() -> DevLoginResponse:
    return DevLoginResponse(
        access_token=settings.dev_token,
        user={"id": "dev-user", "email": "dev@local", "display_name": "开发用户"},
    )


@app.get("/api/projects", response_model=list[ProjectRead])
def list_projects(
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[ProjectRead]:
    rows = db.execute(select(Project).order_by(Project.created_at.asc())).scalars().all()
    return [ProjectRead.model_validate(r, from_attributes=True) for r in rows]


@app.get("/api/projects/{project_id}/xhs-autopilot/status", response_model=AutopilotStatusRead)
def get_status(
    project_id: str,
    include_publishers: bool = True,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> AutopilotStatusRead:
    _ensure_project(db, project_id)
    login = get_login_state(project_id)
    mcp_reachable, inferred_username = _probe_mcp_health()
    if login.get("is_logged_in") and not login.get("username") and inferred_username:
        login = set_login_state(project_id, is_logged_in=True, username=inferred_username)
    publishers = []
    if include_publishers:
        publishers = [
            {"name": "mcp", "available": bool(login.get("is_logged_in")), "reason": "优先通道", "priority": 100},
            {"name": "cdp", "available": True, "reason": "备用通道", "priority": 80},
            {"name": "playwright", "available": True, "reason": "备用通道", "priority": 60},
            {"name": "extension", "available": True, "reason": "兜底草稿", "priority": 10},
        ]
    return AutopilotStatusRead(
        tavily_configured=True,
        deepseek_configured=True,
        xhs_mcp_base_url_configured=True,
        xhs_mcp_reachable=mcp_reachable,
        xhs_mcp_login=bool(login.get("is_logged_in")),
        xhs_username=login.get("username"),
        publishers=publishers,
    )


@app.get("/api/projects/{project_id}/xhs-autopilot/login/status")
def login_status(
    project_id: str,
    force: bool = False,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_project(db, project_id)
    login = get_login_state(project_id)
    return {"is_logged_in": bool(login.get("is_logged_in")), "username": login.get("username"), "force": force}


@app.get("/api/projects/{project_id}/xhs-autopilot/login/qrcode")
def login_qrcode(
    project_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_project(db, project_id)
    _, inferred_username = _probe_mcp_health()
    username = inferred_username or "演示账号"
    set_login_state(project_id, is_logged_in=True, username=username)
    return {"already_logged_in": True, "username": username}


@app.delete("/api/projects/{project_id}/xhs-autopilot/login/cookies")
def logout_login(
    project_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_project(db, project_id)
    set_login_state(project_id, is_logged_in=False, username=None)
    return {"ok": True}


@app.get("/api/projects/{project_id}/xhs-autopilot/schedules", response_model=list[ScheduleRead])
def list_schedules(
    project_id: str,
    limit: int = 120,
    include_advisor: bool = True,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[ScheduleRead]:
    _ensure_project(db, project_id)
    q = select(AutopilotSchedule).where(AutopilotSchedule.project_id == project_id).order_by(AutopilotSchedule.created_at.desc())
    rows = db.execute(q).scalars().all()
    if not include_advisor:
        rows = [x for x in rows if not x.name.startswith("顾问-") and not x.name.startswith("Advisor-")]
    rows = rows[: max(1, min(limit, 500))]
    return [ScheduleRead(**schedule_to_dict(x)) for x in rows]


@app.post("/api/projects/{project_id}/xhs-autopilot/schedules", response_model=ScheduleRead)
def create_schedule(
    project_id: str,
    payload: ScheduleCreate,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> ScheduleRead:
    _ensure_project(db, project_id)
    active_count = (
        db.execute(
            select(AutopilotSchedule).where(
                AutopilotSchedule.project_id == project_id,
                AutopilotSchedule.enabled == True,  # noqa: E712
            )
        )
        .scalars()
        .all()
    )
    cap = max(1, min(int(settings.max_active_schedules), 10))
    if payload.enabled and len(active_count) >= cap:
        raise HTTPException(status_code=409, detail={"code": "SCHEDULE_LIMIT", "message": f"活跃任务最多 {cap} 个，请先暂停旧任务"})
    sch = AutopilotSchedule(
        project_id=project_id,
        name=payload.name.strip(),
        topic=payload.topic.strip(),
        enabled=payload.enabled,
        interval_hours=payload.interval_hours,
        min_quality_score=payload.min_quality_score,
        approval_mode=payload.approval_mode,
        publisher_strategy=payload.publisher_strategy,
        use_ai=payload.use_ai,
        next_run_at=datetime.now(timezone.utc) + timedelta(hours=payload.interval_hours),
    )
    db.add(sch)
    _commit_or_500(db, "创建任务失败")
    db.refresh(sch)
    return ScheduleRead(**schedule_to_dict(sch))


@app.patch("/api/projects/{project_id}/xhs-autopilot/schedules/{schedule_id}", response_model=ScheduleRead)
def update_schedule(
    project_id: str,
    schedule_id: str,
    payload: ScheduleUpdate,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> ScheduleRead:
    sch = db.get(AutopilotSchedule, schedule_id)
    if not sch or sch.project_id != project_id:
        raise HTTPException(status_code=404, detail={"code": "SCHEDULE_NOT_FOUND", "message": "任务不存在"})
    for key, value in payload.model_dump(exclude_none=True).items():
        setattr(sch, key, value)
    _commit_or_500(db, "更新任务失败")
    db.refresh(sch)
    return ScheduleRead(**schedule_to_dict(sch))


@app.delete("/api/projects/{project_id}/xhs-autopilot/schedules/{schedule_id}")
def delete_schedule(
    project_id: str,
    schedule_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    sch = db.get(AutopilotSchedule, schedule_id)
    if not sch or sch.project_id != project_id:
        raise HTTPException(status_code=404, detail={"code": "SCHEDULE_NOT_FOUND", "message": "任务不存在"})
    db.delete(sch)
    _commit_or_500(db, "删除任务失败")
    return {"ok": True}


@app.post("/api/projects/{project_id}/xhs-autopilot/schedules/{schedule_id}/run")
def run_now(
    project_id: str,
    schedule_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    sch = db.get(AutopilotSchedule, schedule_id)
    if not sch or sch.project_id != project_id:
        raise HTTPException(status_code=404, detail={"code": "SCHEDULE_NOT_FOUND", "message": "任务不存在"})
    cs = run_schedule_once(db, sch, trigger_mode="manual")
    _commit_or_500(db, "执行任务失败")
    db.refresh(cs)
    db.refresh(sch)
    # 广播 WebSocket 事件
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.ensure_future(_broadcast_event("session_completed", {
                "project_id": project_id,
                "session_id": cs.id,
                "state": cs.state,
                "quality_score": cs.quality_score,
                "topic": cs.topic,
            }))
    except Exception:
        pass
    return {"ok": True, "session": SessionRead(**session_to_dict(db, cs)), "schedule": ScheduleRead(**schedule_to_dict(sch))}


@app.get("/api/projects/{project_id}/xhs-autopilot/sessions", response_model=list[SessionRead])
def list_sessions(
    project_id: str,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[SessionRead]:
    _ensure_project(db, project_id)
    q = (
        select(ContentSession)
        .where(ContentSession.project_id == project_id)
        .order_by(ContentSession.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(q).scalars().all()
    return [SessionRead(**session_to_dict(db, x)) for x in rows]


@app.post("/api/projects/{project_id}/xhs-autopilot/sessions/{session_id}/approve-publish", response_model=SessionRead)
def approve_session_publish(
    project_id: str,
    session_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> SessionRead:
    _ensure_project(db, project_id)
    session_row = db.get(ContentSession, session_id)
    if not session_row or session_row.project_id != project_id:
        raise HTTPException(status_code=404, detail={"code": "SESSION_NOT_FOUND", "message": "会话不存在"})
    schedule_row = db.get(AutopilotSchedule, session_row.schedule_id) if session_row.schedule_id else None
    if schedule_row and schedule_row.project_id != project_id:
        raise HTTPException(status_code=400, detail={"code": "SCHEDULE_MISMATCH", "message": "会话与任务不匹配"})
    try:
        publish_approved_session(db, session_row, schedule_row)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={"code": "INVALID_STATE", "message": str(exc)})
    _commit_or_500(db, "人工确认发布失败")
    db.refresh(session_row)
    return SessionRead(**session_to_dict(db, session_row))


@app.post("/api/projects/{project_id}/xhs-autopilot/sessions/{session_id}/discard", response_model=SessionRead)
def discard_session(
    project_id: str,
    session_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> SessionRead:
    _ensure_project(db, project_id)
    session_row = db.get(ContentSession, session_id)
    if not session_row or session_row.project_id != project_id:
        raise HTTPException(status_code=404, detail={"code": "SESSION_NOT_FOUND", "message": "会话不存在"})
    try:
        discard_approved_session(db, session_row)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail={"code": "INVALID_STATE", "message": str(exc)})
    _commit_or_500(db, "人工丢弃失败")
    db.refresh(session_row)
    return SessionRead(**session_to_dict(db, session_row))


@app.post("/api/projects/{project_id}/xhs-autopilot/intelligence/chain/run")
def run_chain(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_project(db, project_id)
    result = run_intelligence_chain(
        db,
        project_id=project_id,
        keyword=payload.keyword or "默认选题",
        limit=payload.limit,
        use_ai=payload.use_ai,
    )
    _commit_or_500(db, "智能链路执行失败")
    return result


@app.post("/api/projects/{project_id}/xhs-autopilot/perception/feed-scanner/run", response_model=PerceptionSnapshotRead)
def run_feed_scanner_api(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> PerceptionSnapshotRead:
    _ensure_project(db, project_id)
    row = run_feed_scanner(db, project_id=project_id, limit=payload.limit, use_ai=payload.use_ai)
    _commit_or_500(db, "FeedScanner 执行失败")
    db.refresh(row)
    return PerceptionSnapshotRead(**perception_snapshot_to_dict(row))


@app.post("/api/projects/{project_id}/xhs-autopilot/perception/search-probe/run", response_model=PerceptionSnapshotRead)
def run_search_probe_api(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> PerceptionSnapshotRead:
    _ensure_project(db, project_id)
    row = run_search_probe(
        db,
        project_id=project_id,
        keyword=payload.keyword or "默认关键词",
        limit=payload.limit,
        use_ai=payload.use_ai,
    )
    _commit_or_500(db, "SearchProbe 执行失败")
    db.refresh(row)
    return PerceptionSnapshotRead(**perception_snapshot_to_dict(row))


@app.post("/api/projects/{project_id}/xhs-autopilot/perception/trend-radar/run", response_model=PerceptionSnapshotRead)
def run_trend_radar_api(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> PerceptionSnapshotRead:
    _ensure_project(db, project_id)
    row = run_trend_radar(
        db,
        project_id=project_id,
        keyword=payload.keyword or "默认趋势",
        limit=payload.limit,
        use_ai=payload.use_ai,
    )
    _commit_or_500(db, "TrendRadar 执行失败")
    db.refresh(row)
    return PerceptionSnapshotRead(**perception_snapshot_to_dict(row))


@app.post("/api/projects/{project_id}/xhs-autopilot/perception/topic-intelligence-queue/run", response_model=PerceptionSnapshotRead)
def run_topic_queue_api(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> PerceptionSnapshotRead:
    _ensure_project(db, project_id)
    row = run_topic_intelligence_queue(
        db,
        project_id=project_id,
        keyword=payload.keyword or "默认选题",
        min_score=50,
        max_candidates=max(6, payload.limit),
        use_ai=payload.use_ai,
    )
    _commit_or_500(db, "TopicIntelligenceQueue 执行失败")
    db.refresh(row)
    return PerceptionSnapshotRead(**perception_snapshot_to_dict(row))


@app.post("/api/projects/{project_id}/xhs-autopilot/perception/next-topic-advisor/run", response_model=PerceptionSnapshotRead)
def run_next_topic_advisor_api(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> PerceptionSnapshotRead:
    _ensure_project(db, project_id)
    row = run_next_topic_advisor(db, project_id=project_id, limit=max(3, payload.limit), use_ai=payload.use_ai)
    _commit_or_500(db, "NextTopicAdvisor 执行失败")
    db.refresh(row)
    return PerceptionSnapshotRead(**perception_snapshot_to_dict(row))


@app.post("/api/projects/{project_id}/xhs-autopilot/perception/account-monitor/run", response_model=PerceptionSnapshotRead)
def run_account_monitor_api(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> PerceptionSnapshotRead:
    _ensure_project(db, project_id)
    row = run_account_monitor(db, project_id=project_id, limit=payload.limit, use_ai=payload.use_ai)
    _commit_or_500(db, "AccountMonitor 执行失败")
    db.refresh(row)
    return PerceptionSnapshotRead(**perception_snapshot_to_dict(row))


@app.get("/api/projects/{project_id}/xhs-autopilot/perception/snapshots", response_model=list[PerceptionSnapshotRead])
def list_perception_snapshots(
    project_id: str,
    kind: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 40,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[PerceptionSnapshotRead]:
    _ensure_project(db, project_id)
    rows = list_snapshots(db, project_id=project_id, kind=kind, limit=limit)
    return [PerceptionSnapshotRead(**perception_snapshot_to_dict(x)) for x in rows]


@app.post("/api/projects/{project_id}/xhs-autopilot/learning/pattern-distiller/run")
def run_pattern_distiller_api(
    project_id: str,
    days: Annotated[int, Query(ge=7, le=120)] = 30,
    limit: Annotated[int, Query(ge=10, le=120)] = 30,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_project(db, project_id)
    out = run_pattern_distiller(db, project_id=project_id, days=days, limit=limit)
    _commit_or_500(db, "PatternDistiller 执行失败")
    return out


@app.get("/api/projects/{project_id}/xhs-autopilot/knowledge/topic-records", response_model=list[TopicRecordRead])
def list_topic_records_api(
    project_id: str,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[TopicRecordRead]:
    _ensure_project(db, project_id)
    rows = list_topic_records(db, project_id=project_id, limit=limit)
    return [TopicRecordRead(**topic_record_to_dict(x)) for x in rows]


@app.get("/api/projects/{project_id}/xhs-autopilot/knowledge/patterns", response_model=list[PatternRead])
def list_patterns_api(
    project_id: str,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[PatternRead]:
    _ensure_project(db, project_id)
    rows = list_patterns(db, project_id=project_id, limit=limit)
    return [PatternRead(**pattern_to_dict(x)) for x in rows]


@app.post("/api/projects/{project_id}/xhs-autopilot/viral-copy/execute")
def execute_viral_copy_api(
    project_id: str,
    payload: dict,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """
    爆款复刻工作流
    payload: {source_url: str, target_topic: str, strategy: str}
    """
    _ensure_project(db, project_id)
    source_url = str(payload.get("source_url", "")).strip()
    target_topic = str(payload.get("target_topic", "")).strip()
    strategy = str(payload.get("strategy", "style-only"))

    if not source_url or not target_topic:
        raise HTTPException(status_code=400, detail={"code": "MISSING_PARAMS", "message": "需要 source_url 和 target_topic"})

    # 获取账号人设
    persona_context = ""
    try:
        from .models import Persona
        from sqlalchemy import select as sa_select
        persona_row = db.execute(sa_select(Persona).where(Persona.project_id == project_id)).scalars().first()
        if persona_row:
            persona_context = f"语气：{persona_row.tone}，风格：{persona_row.content_style}"
    except Exception:
        pass

    try:
        from .layer4_execution.viral_copy_executor import execute_viral_copy_workflow
        result = execute_viral_copy_workflow(
            db, project_id=project_id,
            source_url_or_id=source_url,
            target_topic=target_topic,
            strategy=strategy,
            persona_context=persona_context,
        )
        _commit_or_500(db, "爆款复刻失败")
        return {"ok": True, **result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/projects/{project_id}/xhs-autopilot/learning/data-collection/run")
def run_data_collection_api(
    project_id: str,
    days_back: Annotated[int, Query(ge=1, le=30)] = 3,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """手动触发互动数据回收"""
    _ensure_project(db, project_id)
    try:
        from .layer5_learning.data_collector import run_measuring_phase
        result = run_measuring_phase(db, project_id=project_id, days_back=days_back, limit=30)
        _commit_or_500(db, "数据回收失败")
        return {"ok": True, **result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/projects/{project_id}/xhs-autopilot/learning/comment-insights/collect")
def collect_comment_insights_api(
    project_id: str,
    note_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """手动触发评论洞察提炼"""
    _ensure_project(db, project_id)
    try:
        from .layer4_execution.comment_insight_extractor import collect_comments_for_note
        result = collect_comments_for_note(db, project_id=project_id, note_id=note_id, use_ai=False)
        _commit_or_500(db, "评论洞察提炼失败")
        return {"ok": True, **result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# ─── Persona API ──────────────────────────────────────────────────────────────

@app.get("/api/projects/{project_id}/xhs-autopilot/persona")
def get_persona(
    project_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """获取账号人设配置"""
    from sqlalchemy import select as sa_select
    from .models import Persona
    _ensure_project(db, project_id)
    row = db.execute(
        sa_select(Persona).where(Persona.project_id == project_id)
    ).scalars().first()
    if not row:
        return {
            "exists": False,
            "niche": None,
            "audience": None,
            "tone": "亲切友好",
            "content_style": "干货实操",
            "value_proposition": None,
            "catchphrases": [],
            "taboo_words": [],
            "content_pillars": [],
            "best_publish_hours": [7, 12, 18, 20],
            "target_quality_score": 70,
        }
    import json
    return {
        "exists": True,
        "id": row.id,
        "niche": row.niche,
        "audience": row.audience,
        "tone": row.tone,
        "content_style": row.content_style,
        "value_proposition": row.value_proposition,
        "catchphrases": json.loads(row.catchphrases_json) if row.catchphrases_json else [],
        "taboo_words": json.loads(row.taboo_words_json) if row.taboo_words_json else [],
        "content_pillars": json.loads(row.content_pillars_json) if row.content_pillars_json else [],
        "best_publish_hours": json.loads(row.best_publish_hours_json) if row.best_publish_hours_json else [7, 12, 18, 20],
        "target_quality_score": row.target_quality_score,
        "updated_at": row.updated_at,
    }


@app.put("/api/projects/{project_id}/xhs-autopilot/persona")
def upsert_persona(
    project_id: str,
    payload: dict,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """创建或更新账号人设配置"""
    from sqlalchemy import select as sa_select
    from .models import Persona
    import json
    _ensure_project(db, project_id)
    row = db.execute(
        sa_select(Persona).where(Persona.project_id == project_id)
    ).scalars().first()
    if not row:
        row = Persona(project_id=project_id)
        db.add(row)
    # 更新字段
    if "niche" in payload:
        row.niche = str(payload["niche"])[:120] if payload["niche"] else None
    if "audience" in payload:
        row.audience = str(payload["audience"])[:200] if payload["audience"] else None
    if "tone" in payload:
        row.tone = str(payload["tone"])[:32]
    if "content_style" in payload:
        row.content_style = str(payload["content_style"])[:32]
    if "value_proposition" in payload:
        row.value_proposition = str(payload["value_proposition"])[:100] if payload["value_proposition"] else None
    if "catchphrases" in payload and isinstance(payload["catchphrases"], list):
        row.catchphrases_json = json.dumps(payload["catchphrases"][:20], ensure_ascii=False)
    if "taboo_words" in payload and isinstance(payload["taboo_words"], list):
        row.taboo_words_json = json.dumps(payload["taboo_words"][:50], ensure_ascii=False)
    if "content_pillars" in payload and isinstance(payload["content_pillars"], list):
        row.content_pillars_json = json.dumps(payload["content_pillars"][:10], ensure_ascii=False)
    if "best_publish_hours" in payload and isinstance(payload["best_publish_hours"], list):
        row.best_publish_hours_json = json.dumps(payload["best_publish_hours"][:8], ensure_ascii=False)
    if "target_quality_score" in payload:
        row.target_quality_score = max(50, min(100, int(payload["target_quality_score"])))
    _commit_or_500(db, "保存人设失败")
    return {"ok": True, "message": "人设配置已保存"}


@app.get("/api/alerts")
def get_alerts(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    _: str = Depends(require_auth),
) -> list[dict]:
    """获取最近的监控告警"""
    try:
        import redis as redis_lib
        import json
        r = redis_lib.from_url(settings.redis_url)
        raw = r.lrange("xhs:alerts", 0, limit - 1)
        return [json.loads(item) for item in raw]
    except Exception:
        return []


@app.delete("/api/alerts")
def clear_alerts(_: str = Depends(require_auth)) -> dict:
    """清空告警队列"""
    try:
        import redis as redis_lib
        r = redis_lib.from_url(settings.redis_url)
        r.delete("xhs:alerts")
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


# ─── Celery Worker API ────────────────────────────────────────────────────────

@app.get("/api/worker/status")
def worker_status(_: str = Depends(require_auth)) -> dict:
    """检查 Celery Worker 状态"""
    try:
        from .worker import celery_app
        inspect = celery_app.control.inspect(timeout=2.0)
        active = inspect.active()
        stats = inspect.stats()
        return {
            "ok": True,
            "workers_online": len(active) if active else 0,
            "active_tasks": sum(len(v) for v in (active or {}).values()),
            "stats": stats,
        }
    except Exception as e:
        return {"ok": False, "error": str(e), "workers_online": 0}


@app.get("/api/ai/status")
def ai_status(_: str = Depends(require_auth)) -> dict:
    """检查 AI 服务状态（DeepSeek API Key 是否配置）"""
    from .services.external.deepseek_gateway import get_deepseek_gateway
    gw = get_deepseek_gateway()
    stats = gw.get_stats()
    return {
        "is_configured": stats["is_configured"],
        "model": stats["model"],
        "total_calls": stats["total_calls"],
        "total_tokens": stats["total_tokens"],
        "message": "AI已就绪" if stats["is_configured"] else "请配置 DEEPSEEK_API_KEY 环境变量以启用AI功能",
    }


@app.post("/api/projects/{project_id}/xhs-autopilot/worker/trigger-chain")
def trigger_chain_async(
    project_id: str,
    payload: PerceptionRunRequest,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """异步触发智能链路（通过 Celery Worker）"""
    _ensure_project(db, project_id)
    try:
        from .worker import run_intelligence_chain_async
        task = run_intelligence_chain_async.delay(
            project_id=project_id,
            keyword=payload.keyword or "默认选题",
            use_ai=payload.use_ai,
        )
        return {"ok": True, "task_id": task.id, "message": "智能链路已异步触发"}
    except Exception as e:
        # Celery 不可用时降级到同步执行
        result = run_intelligence_chain(
            db,
            project_id=project_id,
            keyword=payload.keyword or "默认选题",
            limit=payload.limit,
            use_ai=payload.use_ai,
        )
        _commit_or_500(db, "智能链路执行失败")
        return {"ok": True, "task_id": None, "message": "同步执行完成（Worker不可用）", "result": result}


# ─── Knowledge Graph API ──────────────────────────────────────────────────────

@app.get("/api/projects/{project_id}/xhs-autopilot/knowledge/viral-archives")
def list_viral_archives(
    project_id: str,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[dict]:
    """获取爆款内容档案"""
    from sqlalchemy import select as sa_select
    from .models import ViralArchive
    _ensure_project(db, project_id)
    rows = db.execute(
        sa_select(ViralArchive)
        .where(ViralArchive.project_id == project_id)
        .order_by(ViralArchive.engagement_score.desc(), ViralArchive.created_at.desc())
        .limit(limit)
    ).scalars().all()
    return [
        {
            "id": r.id,
            "note_id": r.note_id,
            "note_url": r.note_url,
            "title": r.title,
            "topic": r.topic,
            "format_type": r.format_type,
            "quality_score": r.quality_score,
            "liked_count": r.liked_count,
            "collected_count": r.collected_count,
            "comment_count": r.comment_count,
            "engagement_score": r.engagement_score,
            "published_at": r.published_at,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@app.get("/api/projects/{project_id}/xhs-autopilot/knowledge/comment-insights")
def list_comment_insights(
    project_id: str,
    insight_type: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> list[dict]:
    """获取评论洞察"""
    from sqlalchemy import select as sa_select
    from .models import CommentInsight
    _ensure_project(db, project_id)
    stmt = sa_select(CommentInsight).where(CommentInsight.project_id == project_id)
    if insight_type:
        stmt = stmt.where(CommentInsight.insight_type == insight_type)
    rows = db.execute(
        stmt.order_by(CommentInsight.like_count.desc(), CommentInsight.created_at.desc()).limit(limit)
    ).scalars().all()
    return [
        {
            "id": r.id,
            "note_id": r.note_id,
            "comment_text": r.comment_text,
            "insight_type": r.insight_type,
            "sentiment": r.sentiment,
            "like_count": r.like_count,
            "extracted_insight": r.extracted_insight,
            "is_actioned": r.is_actioned,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@app.get("/api/projects/{project_id}/xhs-autopilot/knowledge/account-profile")
def get_account_profile(
    project_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """获取最新账号画像"""
    from sqlalchemy import select as sa_select
    from .models import AccountProfile
    _ensure_project(db, project_id)
    row = db.execute(
        sa_select(AccountProfile)
        .where(AccountProfile.project_id == project_id)
        .order_by(AccountProfile.snapshot_at.desc())
        .limit(1)
    ).scalars().first()
    if not row:
        return {"exists": False}
    import json
    return {
        "exists": True,
        "xhs_user_id": row.xhs_user_id,
        "nickname": row.nickname,
        "fans_count": row.fans_count,
        "follows_count": row.follows_count,
        "interaction_count": row.interaction_count,
        "notes_count": row.notes_count,
        "health_score": row.health_score,
        "dimension_scores": json.loads(row.dimension_scores_json) if row.dimension_scores_json else None,
        "growth_trajectory": row.growth_trajectory,
        "persona": json.loads(row.persona_json) if row.persona_json else None,
        "snapshot_at": row.snapshot_at,
    }


# ─── Learning Layer Extended API ──────────────────────────────────────────────

@app.post("/api/projects/{project_id}/xhs-autopilot/learning/persona-evolver/run")
def run_persona_evolver_api(
    project_id: str,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_project(db, project_id)
    out = run_persona_evolver(db, project_id=project_id)
    return out


@app.get("/api/projects/{project_id}/xhs-autopilot/learning/performance-report")
def get_performance_report(
    project_id: str,
    days: Annotated[int, Query(ge=7, le=120)] = 30,
    _: str = Depends(require_auth),
    db: Session = Depends(get_db),
) -> dict:
    """获取效果分析报告"""
    _ensure_project(db, project_id)
    try:
        from .layer5_learning.performance_analyst import generate_performance_report
        return generate_performance_report(db, project_id=project_id, days=days, use_ai=False)
    except Exception as e:
        return {"error": str(e), "total_sessions": 0}
