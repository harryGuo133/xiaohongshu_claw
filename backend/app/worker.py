"""
Celery Worker & Beat 调度器

全托管自动驾驶的核心调度引擎：
- Beat: 每分钟扫描到期任务，触发执行
- Worker: 异步执行内容创作全链路

架构位置：Layer 4 执行层 - PublisherDispatcher 的调度入口
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from celery import Celery
from celery.schedules import crontab
from sqlalchemy import select

from .settings import settings

logger = logging.getLogger(__name__)

# ─── Celery App ───────────────────────────────────────────────────────────────

celery_app = Celery(
    "xhs_worker",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    # Beat 调度：每分钟扫描到期任务
    beat_schedule={
        "scan-due-schedules": {
            "task": "app.worker.scan_and_run_due_schedules",
            "schedule": 60.0,  # 每60秒执行一次
        },
        "daily-pattern-distill": {
            "task": "app.worker.run_daily_pattern_distill",
            "schedule": crontab(hour=3, minute=0),  # 每天凌晨3点
        },
        "daily-next-topic-advisor": {
            "task": "app.worker.run_daily_next_topic_advisor",
            "schedule": crontab(hour=6, minute=0),  # 每天早上6点
        },
        "hourly-data-collection": {
            "task": "app.worker.run_hourly_data_collection",
            "schedule": crontab(minute=30),  # 每小时30分执行
        },
    },
    # 任务超时设置
    task_soft_time_limit=300,  # 5分钟软超时
    task_time_limit=600,       # 10分钟硬超时
    # 并发设置
    worker_concurrency=2,
    worker_prefetch_multiplier=1,
)


# ─── Tasks ────────────────────────────────────────────────────────────────────

@celery_app.task(name="app.worker.scan_and_run_due_schedules", bind=True, max_retries=3)
def scan_and_run_due_schedules(self):
    """
    扫描所有到期的自动驾驶任务并触发执行
    
    每分钟运行，检查 next_run_at <= now 且 enabled=True 的任务
    """
    from .db import SessionLocal
    from .models import AutopilotSchedule
    from .services import run_schedule_once

    db = SessionLocal()
    triggered = 0
    errors = 0

    try:
        now = datetime.now(timezone.utc)

        # 查询所有到期的启用任务
        due_schedules = db.execute(
            select(AutopilotSchedule)
            .where(
                AutopilotSchedule.enabled == True,  # noqa: E712
                AutopilotSchedule.next_run_at <= now,
            )
            .order_by(AutopilotSchedule.next_run_at.asc())
            .limit(10)  # 每次最多处理10个，避免积压
        ).scalars().all()

        logger.info(f"[Beat] 扫描到 {len(due_schedules)} 个到期任务")

        for schedule in due_schedules:
            try:
                # 异步触发单个任务执行
                run_single_schedule.delay(schedule.id)
                triggered += 1
                logger.info(f"[Beat] 触发任务: {schedule.name} ({schedule.id[:8]})")
            except Exception as e:
                errors += 1
                logger.error(f"[Beat] 触发任务失败: {schedule.name} - {e}")

        db.commit()

    except Exception as e:
        db.rollback()
        logger.error(f"[Beat] 扫描任务失败: {e}")
        raise self.retry(exc=e, countdown=30)
    finally:
        db.close()

    return {"triggered": triggered, "errors": errors, "scanned": len(due_schedules) if 'due_schedules' in dir() else 0}


@celery_app.task(name="app.worker.run_single_schedule", bind=True, max_retries=2)
def run_single_schedule(self, schedule_id: str):
    """
    执行单个自动驾驶任务（完整创作链路）
    使用 Redis 分布式锁防止重复执行
    """
    from .db import SessionLocal
    from .models import AutopilotSchedule
    from .services import run_schedule_once

    # 分布式锁：防止同一任务并发/重复执行
    lock_key = f"xhs:task_lock:{schedule_id}"
    lock_ttl = 600  # 10分钟锁超时
    lock_acquired = False

    try:
        import redis as redis_lib
        r = redis_lib.from_url(settings.redis_url)
        lock_acquired = bool(r.set(lock_key, "1", nx=True, ex=lock_ttl))
        if not lock_acquired:
            logger.info(f"[Worker] 任务正在执行中，跳过重复触发: {schedule_id}")
            return {"ok": False, "error": "task_already_running"}
    except Exception as e:
        logger.warning(f"[Worker] Redis锁获取失败，继续执行: {e}")
        lock_acquired = False  # 锁失败时仍继续执行，但不会释放

    db = SessionLocal()

    try:
        schedule = db.get(AutopilotSchedule, schedule_id)
        if not schedule:
            logger.warning(f"[Worker] 任务不存在: {schedule_id}")
            return {"ok": False, "error": "schedule_not_found"}

        if not schedule.enabled:
            logger.info(f"[Worker] 任务已禁用，跳过: {schedule.name}")
            return {"ok": False, "error": "schedule_disabled"}

        logger.info(f"[Worker] 开始执行任务: {schedule.name} - {schedule.topic}")

        session = run_schedule_once(db, schedule, trigger_mode="auto")
        db.commit()

        logger.info(f"[Worker] 任务完成: {schedule.name} -> state={session.state}, quality={session.quality_score}")

        # 监控告警：连续失败通知
        if session.state in ("REJECTED", "PUBLISH_FAILED", "SKIPPED"):
            fail_streak = int(schedule.fail_streak or 0)
            if fail_streak >= 2:
                _send_alert(
                    level="warning",
                    title=f"任务连续失败告警",
                    message=f"任务「{schedule.name}」已连续失败{fail_streak}次，最新状态：{session.state}",
                    data={"schedule_id": schedule_id, "fail_streak": fail_streak, "state": session.state},
                )

        return {
            "ok": True,
            "session_id": session.id,
            "state": session.state,
            "quality_score": session.quality_score,
        }

    except Exception as e:
        db.rollback()
        logger.error(f"[Worker] 任务执行失败: {schedule_id} - {e}")
        _send_alert(
            level="error",
            title="任务执行异常",
            message=f"任务 {schedule_id[:8]} 执行时发生异常: {str(e)[:200]}",
            data={"schedule_id": schedule_id, "error": str(e)},
        )
        raise self.retry(exc=e, countdown=60)
    finally:
        db.close()
        # 释放分布式锁
        if lock_acquired:
            try:
                import redis as redis_lib
                r = redis_lib.from_url(settings.redis_url)
                r.delete(lock_key)
            except Exception:
                pass


def _send_alert(level: str, title: str, message: str, data: dict | None = None) -> None:
    """
    发送监控告警

    当前实现：写入日志 + Redis告警队列
    可扩展：接入钉钉/企微/邮件等通知渠道
    """
    import json
    from datetime import datetime, timezone

    alert = {
        "level": level,
        "title": title,
        "message": message,
        "data": data or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # 写入日志
    if level == "error":
        logger.error(f"[ALERT] {title}: {message}")
    elif level == "warning":
        logger.warning(f"[ALERT] {title}: {message}")
    else:
        logger.info(f"[ALERT] {title}: {message}")

    # 写入 Redis 告警队列（前端可轮询）
    try:
        import redis
        r = redis.from_url(settings.redis_url)
        r.lpush("xhs:alerts", json.dumps(alert, ensure_ascii=False))
        r.ltrim("xhs:alerts", 0, 99)  # 保留最近100条
        r.expire("xhs:alerts", 86400 * 7)  # 7天过期
    except Exception:
        pass  # Redis不可用时不影响主流程



@celery_app.task(name="app.worker.run_daily_pattern_distill")
def run_daily_pattern_distill():
    """
    每日模式提炼任务（凌晨3点）
    
    分析近30天会话，更新Pattern知识库
    """
    from .db import SessionLocal
    from .models import Project
    from .services import run_pattern_distiller

    db = SessionLocal()
    results = []

    try:
        projects = db.execute(
            select(Project).where(Project.status == "active")
        ).scalars().all()

        for project in projects:
            try:
                result = run_pattern_distiller(db, project_id=project.id, days=30, limit=50)
                db.commit()
                results.append({"project_id": project.id, "result": result})
                logger.info(f"[Beat] 模式提炼完成: {project.name} - {result.get('summary', '')}")
            except Exception as e:
                db.rollback()
                logger.error(f"[Beat] 模式提炼失败: {project.name} - {e}")

    finally:
        db.close()

    return {"projects_processed": len(results), "results": results}


@celery_app.task(name="app.worker.run_daily_next_topic_advisor")
def run_daily_next_topic_advisor():
    """
    每日下期选题推荐（早上6点）
    
    基于历史数据推荐下期话题，并自动创建高优先级任务
    """
    from .db import SessionLocal
    from .models import Project
    from .services import run_next_topic_advisor

    db = SessionLocal()
    results = []

    try:
        projects = db.execute(
            select(Project).where(Project.status == "active")
        ).scalars().all()

        for project in projects:
            try:
                snap = run_next_topic_advisor(db, project_id=project.id, limit=6, use_ai=False)
                db.commit()
                results.append({"project_id": project.id, "snapshot_id": snap.id})
                logger.info(f"[Beat] 选题推荐完成: {project.name}")
            except Exception as e:
                db.rollback()
                logger.error(f"[Beat] 选题推荐失败: {project.name} - {e}")

    finally:
        db.close()

    return {"projects_processed": len(results)}


@celery_app.task(name="app.worker.run_intelligence_chain_async")
def run_intelligence_chain_async(project_id: str, keyword: str, use_ai: bool = False):
    """
    异步运行完整智能链路
    
    Args:
        project_id: 项目ID
        keyword: 关键词
        use_ai: 是否使用AI
    """
    from .db import SessionLocal
    from .services import run_intelligence_chain

    db = SessionLocal()
    try:
        result = run_intelligence_chain(db, project_id=project_id, keyword=keyword, use_ai=use_ai)
        db.commit()
        logger.info(f"[Worker] 智能链路完成: {project_id} - {keyword}")
        return {"ok": True, "summary": result.get("summary")}
    except Exception as e:
        db.rollback()
        logger.error(f"[Worker] 智能链路失败: {project_id} - {e}")
        return {"ok": False, "error": str(e)}
    finally:
        db.close()


@celery_app.task(name="app.worker.run_hourly_data_collection")
def run_hourly_data_collection():
    """
    每小时数据回收任务（每小时30分执行）

    回收近3天已发布内容的互动数据，写入 ViralArchive。
    同时触发 2h/24h/72h 三次采样逻辑。
    """
    from .db import SessionLocal
    from .models import Project, ContentSession, ContentSessionStateLog
    from .services.layer5_learning.data_collector import run_measuring_phase, collect_session_metrics
    from sqlalchemy import select

    db = SessionLocal()
    results = []

    try:
        projects = db.execute(
            select(Project).where(Project.status == "active")
        ).scalars().all()

        now = datetime.now(timezone.utc)

        for project in projects:
            try:
                # 批量回收近3天数据
                result = run_measuring_phase(db, project_id=project.id, days_back=3, limit=20)
                db.commit()
                results.append({"project_id": project.id, "result": result})

                # 触发 2h/24h/72h 三次采样：找到刚好到达采样时间点的会话
                for hours_ago, label in [(2, "2h"), (24, "24h"), (72, "72h")]:
                    window_start = now - timedelta(hours=hours_ago + 0.5)
                    window_end = now - timedelta(hours=hours_ago - 0.5)
                    sessions_at_window = db.execute(
                        select(ContentSession)
                        .where(
                            ContentSession.project_id == project.id,
                            ContentSession.state.in_(["LEARNED", "PUBLISHED", "MEASURING"]),
                            ContentSession.created_at >= window_start,
                            ContentSession.created_at <= window_end,
                        )
                    ).scalars().all()

                    for session in sessions_at_window:
                        try:
                            metrics = collect_session_metrics(db, session)
                            if metrics.get("collected"):
                                logger.info(
                                    f"[Beat] {label}采样完成: {session.topic[:20]} "
                                    f"engagement={metrics.get('engagement_score', 0)}"
                                )
                        except Exception as e:
                            logger.error(f"[Beat] {label}采样失败: {session.id[:8]} - {e}")

                db.commit()

            except Exception as e:
                db.rollback()
                logger.error(f"[Beat] 数据回收失败: {project.name} - {e}")

    finally:
        db.close()

    return {"projects_processed": len(results), "results": results}
