from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    schedules: Mapped[list["AutopilotSchedule"]] = relationship(back_populates="project", cascade="all,delete")
    sessions: Mapped[list["ContentSession"]] = relationship(back_populates="project", cascade="all,delete")
    snapshots: Mapped[list["PerceptionSnapshot"]] = relationship(back_populates="project", cascade="all,delete")
    topic_records: Mapped[list["TopicRecord"]] = relationship(back_populates="project", cascade="all,delete")
    patterns: Mapped[list["Pattern"]] = relationship(back_populates="project", cascade="all,delete")
    viral_archives: Mapped[list["ViralArchive"]] = relationship(back_populates="project", cascade="all,delete")
    comment_insights: Mapped[list["CommentInsight"]] = relationship(back_populates="project", cascade="all,delete")
    account_profiles: Mapped[list["AccountProfile"]] = relationship(back_populates="project", cascade="all,delete")
    personas: Mapped[list["Persona"]] = relationship(back_populates="project", cascade="all,delete")


class AutopilotSchedule(Base):
    __tablename__ = "autopilot_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    interval_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    min_quality_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    approval_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="auto")
    publisher_strategy: Mapped[str] = mapped_column(String(16), nullable=False, default="auto")
    use_ai: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fail_streak: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    project: Mapped[Project] = relationship(back_populates="schedules")
    sessions: Mapped[list["ContentSession"]] = relationship(back_populates="schedule")


class ContentSession(Base):
    __tablename__ = "content_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    schedule_id: Mapped[str | None] = mapped_column(ForeignKey("autopilot_schedules.id", ondelete="SET NULL"), nullable=True, index=True)
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="CREATED")
    trigger_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    potential_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quality_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 效果数据（发布后回收）
    metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 效果报告（PerformanceAnalyst生成）
    performance_report_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    project: Mapped[Project] = relationship(back_populates="sessions")
    schedule: Mapped[AutopilotSchedule | None] = relationship(back_populates="sessions")
    state_logs: Mapped[list["ContentSessionStateLog"]] = relationship(back_populates="session", cascade="all,delete")
    payload: Mapped["ContentSessionPayload | None"] = relationship(back_populates="session", cascade="all,delete")


class ContentSessionStateLog(Base):
    __tablename__ = "content_session_state_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(ForeignKey("content_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(40), nullable=False)
    detail_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, index=True)

    session: Mapped[ContentSession] = relationship(back_populates="state_logs")


class ContentSessionPayload(Base):
    __tablename__ = "content_session_payloads"
    __table_args__ = (UniqueConstraint("session_id", name="uq_content_session_payload_session"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(ForeignKey("content_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    quality_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    package_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    publish_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    session: Mapped[ContentSession] = relationship(back_populates="payload")


class PerceptionSnapshot(Base):
    __tablename__ = "perception_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    query_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="simulated")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="success")
    input_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    project: Mapped[Project] = relationship(back_populates="snapshots")


class TopicRecord(Base):
    __tablename__ = "topic_records"
    __table_args__ = (UniqueConstraint("project_id", "topic_text", name="uq_topic_records_project_topic"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_text: Mapped[str] = mapped_column(String(500), nullable=False)  # Changed from Text to String(500) for UNIQUE constraint
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_performance_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    best_format: Mapped[str | None] = mapped_column(String(24), nullable=True)
    should_avoid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    related_patterns: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    project: Mapped[Project] = relationship(back_populates="topic_records")


class Pattern(Base):
    __tablename__ = "patterns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    pattern_type: Mapped[str] = mapped_column(String(32), nullable=False, default="structure")
    avg_performance_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    project: Mapped[Project] = relationship(back_populates="patterns")


class ViralArchive(Base):
    """爆款内容档案库 - 记录已发布的高互动内容"""
    __tablename__ = "viral_archives"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("content_sessions.id", ondelete="SET NULL"), nullable=True, index=True)
    note_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)  # 小红书笔记ID
    note_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic: Mapped[str] = mapped_column(String(500), nullable=False)
    format_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    quality_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 互动数据（发布后回收）
    liked_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    collected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    comment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    share_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # 综合互动分（用于排序）
    engagement_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # 内容快照
    content_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # {title, body, tags}
    pattern_names: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON数组
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    project: Mapped[Project] = relationship(back_populates="viral_archives")


class CommentInsight(Base):
    """评论洞察库 - 记录高价值评论和用户反馈"""
    __tablename__ = "comment_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    note_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    comment_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    comment_text: Mapped[str] = mapped_column(Text, nullable=False)
    # 分类
    insight_type: Mapped[str] = mapped_column(String(32), nullable=False, default="general")
    # insight_type: pain_point/question/praise/suggestion/general
    sentiment: Mapped[str] = mapped_column(String(16), nullable=False, default="neutral")
    # sentiment: positive/negative/neutral
    like_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # 提炼的洞察
    extracted_insight: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 是否已用于内容优化
    is_actioned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)

    project: Mapped[Project] = relationship(back_populates="comment_insights")


class AccountProfile(Base):
    """账号画像 - 记录账号健康度历史"""
    __tablename__ = "account_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    # 账号基础信息
    xhs_user_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    nickname: Mapped[str | None] = mapped_column(String(120), nullable=True)
    fans_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    follows_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    interaction_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # 健康度快照
    health_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dimension_scores_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    growth_trajectory: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # 人设信息
    persona_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)

    project: Mapped[Project] = relationship(back_populates="account_profiles")


class Persona(Base):
    """账号人设配置 - 注入创作层的人设信息"""
    __tablename__ = "personas"
    __table_args__ = (UniqueConstraint("project_id", name="uq_personas_project"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    # 基础人设
    niche: Mapped[str | None] = mapped_column(String(120), nullable=True)
    audience: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tone: Mapped[str] = mapped_column(String(32), nullable=False, default="亲切友好")
    content_style: Mapped[str] = mapped_column(String(32), nullable=False, default="干货实操")
    value_proposition: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # 语言特征
    catchphrases_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    taboo_words_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_pillars_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 发布策略
    best_publish_hours_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_quality_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc, onupdate=now_utc)

    project: Mapped["Project"] = relationship(back_populates="personas")
