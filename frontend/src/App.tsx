import { useCallback, useEffect, useMemo, useRef, useState } from "react"

// ─── Types ───────────────────────────────────────────────────────────────────

type Project = { id: string; name: string; description: string | null; status: string }

type Status = {
  xhs_mcp_reachable: boolean | null
  xhs_mcp_login: boolean | null
  xhs_username: string | null
  publishers: Array<{ name: string; available: boolean; reason: string; priority: number }>
}

type Schedule = {
  id: string; project_id: string; name: string; topic: string; enabled: boolean
  interval_hours: number; min_quality_score: number; approval_mode: string
  publisher_strategy: string; use_ai: boolean; last_status: string
  last_error: string | null; next_run_at: string | null; last_run_at: string | null
}

type Session = {
  id: string; topic: string; state: string; trigger_mode: string
  potential_score: number | null; quality_score: number | null
  summary: string | null; error: string | null; created_at: string
  quality?: {
    score: number; verdict: string
    roles: Record<string, number>
    issues: string[]; suggestions?: string[]; rounds?: number
  } | null
  package?: {
    note?: { title: string; body: string; tags: string[]; format: string }
    angle_competitor?: { candidates: unknown[]; selected: Record<string, unknown> }
    insight_bundle?: Record<string, unknown>
  } | null
  publish?: { success?: boolean; channel?: string | null; note_url?: string | null; is_draft?: boolean; attempts?: Array<{ channel: string; ok: boolean; reason: string }> } | null
  state_history?: Array<{ state: string; at: string; detail: Record<string, unknown> | null }>
}

type Snapshot = {
  id: string; kind: string; query_text: string | null; source: string
  output_json: Record<string, unknown> | null; error: string | null; created_at: string
}

type TopicRecord = {
  id: string; topic_text: string; usage_count: number
  avg_performance_score: number; best_format: string | null
  should_avoid_until: string | null; related_patterns: string[]
}

type Pattern = {
  id: string; name: string; pattern_type: string; avg_performance_score: number
  usage_count: number; success_count: number; status: string; confidence: string
}

type ViralArchive = {
  id: string; title: string; topic: string; format_type: string | null
  quality_score: number | null; liked_count: number; collected_count: number
  comment_count: number; engagement_score: number; note_url: string | null
  published_at: string | null
}

type CommentInsight = {
  id: string; comment_text: string; insight_type: string; sentiment: string
  like_count: number; extracted_insight: string | null; is_actioned: boolean
}

type AccountProfile = {
  exists: boolean; nickname?: string; fans_count?: number; notes_count?: number
  health_score?: number; dimension_scores?: Record<string, number>
  growth_trajectory?: string; snapshot_at?: string
}

type Persona = {
  exists: boolean; niche?: string; audience?: string; tone?: string
  content_style?: string; value_proposition?: string
  catchphrases?: string[]; taboo_words?: string[]; content_pillars?: string[]
  target_quality_score?: number
}

type AIStatus = { is_configured: boolean; model: string; total_calls: number; total_tokens: number }
type WorkerStatus = { ok: boolean; workers_online: number; active_tasks: number }
type Alert = { level: string; title: string; message: string; timestamp: string }

// ─── API ─────────────────────────────────────────────────────────────────────

const API = "http://localhost:8000"
const TOKEN_KEY = "xhs_token"

function getToken() { return localStorage.getItem(TOKEN_KEY) || "" }
function setToken(t: string) { localStorage.setItem(TOKEN_KEY, t) }

async function api<T>(path: string, opts?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(opts?.headers as Record<string, string>) }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(`${API}${path}`, { ...opts, headers })
  const text = await res.text()
  if (!res.ok) throw new Error(text || `HTTP ${res.status}`)
  return JSON.parse(text) as T
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function fmt(v: string | null | undefined) {
  if (!v) return "—"
  try { return new Date(v).toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }) }
  catch { return "—" }
}

function fmtRelative(v: string | null | undefined) {
  if (!v) return "—"
  try {
    const diff = Date.now() - new Date(v).getTime()
    const m = Math.floor(diff / 60000)
    if (m < 1) return "刚刚"
    if (m < 60) return `${m}分钟前`
    const h = Math.floor(m / 60)
    if (h < 24) return `${h}小时前`
    return `${Math.floor(h / 24)}天前`
  } catch { return "—" }
}

function scoreColor(s: number | null) {
  if (s === null) return "var(--text-muted)"
  if (s >= 80) return "var(--green)"
  if (s >= 65) return "var(--yellow)"
  return "var(--red)"
}

function stateConfig(state: string): { color: string; bg: string; label: string } {
  const map: Record<string, { color: string; bg: string; label: string }> = {
    LEARNED:       { color: "#065f46", bg: "var(--green-bg)", label: "已完成" },
    PUBLISHED:     { color: "#065f46", bg: "var(--green-bg)", label: "已发布" },
    APPROVED:      { color: "#1d4ed8", bg: "var(--blue-bg)", label: "待确认" },
    REVIEWING:     { color: "#6d28d9", bg: "var(--purple-bg)", label: "评审中" },
    DRAFTING:      { color: "#6d28d9", bg: "var(--purple-bg)", label: "创作中" },
    STRATEGIZING:  { color: "#c2410c", bg: "var(--orange-bg)", label: "策略中" },
    RESEARCHING:   { color: "#c2410c", bg: "var(--orange-bg)", label: "研究中" },
    PUBLISHING:    { color: "#1d4ed8", bg: "var(--blue-bg)", label: "发布中" },
    MEASURING:     { color: "#1d4ed8", bg: "var(--blue-bg)", label: "数据中" },
    ENGAGING:      { color: "#1d4ed8", bg: "var(--blue-bg)", label: "互动中" },
    REJECTED:      { color: "#dc2626", bg: "#fff1f2", label: "已拒绝" },
    PUBLISH_FAILED:{ color: "#dc2626", bg: "#fff1f2", label: "发布失败" },
    SKIPPED:       { color: "#6b7280", bg: "#f3f4f6", label: "已跳过" },
    CREATED:       { color: "#6b7280", bg: "#f3f4f6", label: "已创建" },
  }
  return map[state] || { color: "#6b7280", bg: "#f3f4f6", label: state }
}

function StateBadge({ state }: { state: string }) {
  const cfg = stateConfig(state)
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: "2px 8px", borderRadius: 999, fontSize: 11, fontWeight: 700, background: cfg.bg, color: cfg.color }}>
      {cfg.label}
    </span>
  )
}

function ScoreRing({ score }: { score: number | null }) {
  const color = scoreColor(score)
  return (
    <span className="score-ring" style={{ color, borderColor: color }}>
      {score ?? "—"}
    </span>
  )
}

function ProgressBar({ value, color = "var(--red)" }: { value: number; color?: string }) {
  return (
    <div className="progress-bar">
      <div className="progress-fill" style={{ width: `${Math.min(100, Math.max(0, value))}%`, background: color }} />
    </div>
  )
}

// ─── Toast ────────────────────────────────────────────────────────────────────

function useToast() {
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" | "info" } | null>(null)
  const timerRef = useRef<ReturnType<typeof setTimeout>>()

  const show = useCallback((msg: string, type: "success" | "error" | "info" = "info") => {
    if (timerRef.current) clearTimeout(timerRef.current)
    setToast({ msg, type })
    timerRef.current = setTimeout(() => setToast(null), 3500)
  }, [])

  const ToastEl = toast ? (
    <div className={`toast-bar ${toast.type === "error" ? "error" : toast.type === "success" ? "success" : ""}`}>
      {toast.msg}
    </div>
  ) : null

  return { show, ToastEl }
}


// ─── Session Detail Modal ─────────────────────────────────────────────────────

function SessionModal({ session, onClose, onApprove, onDiscard, busy }: {
  session: Session; onClose: () => void
  onApprove: (id: string) => void; onDiscard: (id: string) => void; busy: boolean
}) {
  const cfg = stateConfig(session.state)
  const quality = session.quality
  const pkg = session.package
  const publish = session.publish
  const history = session.state_history || []

  const roleLabels: Record<string, string> = {
    content_scorer: "内容价值", persona_coach: "人设一致",
    platform_auditor: "平台合规", reader_empathy: "读者共鸣", engagement_predictor: "互动预测"
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <div className="modal-title">{session.topic}</div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 6 }}>
              <StateBadge state={session.state} />
              {session.quality_score !== null && <ScoreRing score={session.quality_score} />}
              <span style={{ fontSize: 11, color: "var(--text-muted)" }}>{fmt(session.created_at)}</span>
            </div>
          </div>
          <button className="btn btn-ghost btn-icon" onClick={onClose} style={{ fontSize: 18, lineHeight: 1 }}>×</button>
        </div>

        <div className="modal-body">
          {/* 操作区 */}
          {(session.state === "APPROVED" || session.state === "PUBLISH_FAILED") && (
            <div style={{ background: "var(--blue-bg)", border: "1px solid var(--blue-border)", borderRadius: "var(--r-md)", padding: "12px 16px", marginBottom: 20, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
              <div>
                <div style={{ fontSize: 13, fontWeight: 700, color: "#1d4ed8" }}>
                  {session.state === "APPROVED" ? "⏳ 等待人工确认发布" : "🔄 发布失败，可重试"}
                </div>
                <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
                  请查看下方草稿内容和质量评审结果后决定
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
                <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => onApprove(session.id)}>✅ 确认发布</button>
                <button className="btn btn-danger btn-sm" disabled={busy} onClick={() => onDiscard(session.id)}>丢弃</button>
              </div>
            </div>
          )}

          {/* 3角度对比 */}
          {pkg?.angle_competitor?.candidates && (pkg.angle_competitor.candidates as unknown[]).length > 0 && (
            <div className="modal-section">
              <div className="modal-section-title">🎯 3个角度对比</div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
                {(pkg.angle_competitor.candidates as Array<Record<string, unknown>>).map((c, i) => {
                  const isSelected = (pkg.angle_competitor?.selected as Record<string, unknown>)?.angle === c.angle
                  return (
                    <div key={i} style={{ border: `2px solid ${isSelected ? "var(--red)" : "var(--border)"}`, borderRadius: "var(--r-md)", padding: "10px 12px", background: isSelected ? "#fff5f6" : "var(--surface-2)" }}>
                      {isSelected && <div style={{ fontSize: 10, fontWeight: 700, color: "var(--red)", marginBottom: 4 }}>AI 已选择</div>}
                      <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 4 }}>{String(c.angle || "")}</div>
                      <div style={{ fontSize: 11, color: "var(--text-muted)", marginBottom: 6, fontStyle: "italic" }}>"{String(c.hook || "").slice(0, 35)}..."</div>
                      <div style={{ display: "flex", gap: 8 }}>
                        <span style={{ fontSize: 11, color: "var(--blue)" }}>CTR {String(c.predicted_ctr || 0)}%</span>
                        <span style={{ fontSize: 11, color: "var(--green)" }}>收藏 {String(c.predicted_save || 0)}%</span>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {/* 草稿内容 */}
          {pkg?.note && (
            <div className="modal-section">
              <div className="modal-section-title">📝 草稿内容</div>
              <div style={{ background: "var(--surface-2)", border: "1px solid var(--border)", borderRadius: "var(--r-md)", padding: "14px 16px" }}>
                <div style={{ fontSize: 15, fontWeight: 700, marginBottom: 8 }}>{pkg.note.title}</div>
                <div style={{ fontSize: 13, color: "var(--text-secondary)", lineHeight: 1.7, whiteSpace: "pre-wrap", marginBottom: 10 }}>{pkg.note.body}</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                  {(pkg.note.tags || []).map((tag, i) => (
                    <span key={i} style={{ padding: "2px 8px", borderRadius: 999, fontSize: 11, fontWeight: 600, background: "var(--blue-bg)", color: "#1d4ed8", border: "1px solid var(--blue-border)" }}>{tag}</span>
                  ))}
                </div>
                {pkg.note.format && <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 8 }}>格式：{pkg.note.format}</div>}
              </div>
            </div>
          )}

          {/* Quality Council */}
          {quality && (
            <div className="modal-section">
              <div className="modal-section-title" style={{ justifyContent: "space-between" }}>
                <span>🏛 质量议会评审</span>
                <span style={{ fontSize: 11, color: quality.verdict === "pass" ? "var(--green)" : "var(--red)", fontWeight: 700 }}>
                  {quality.verdict === "pass" ? "✅ 通过" : quality.verdict === "warn" ? "⚠ 警告" : "❌ 拒绝"}
                  {quality.rounds && quality.rounds > 1 ? ` (${quality.rounds}轮)` : ""}
                </span>
              </div>
              {quality.roles && Object.keys(quality.roles).length > 0 && (
                <div className="qc-grid">
                  {Object.entries(quality.roles).map(([role, score]) => (
                    <div key={role} className="qc-role">
                      <div className="qc-role-name">{roleLabels[role] || role}</div>
                      <div className="qc-score" style={{ color: scoreColor(score as number) }}>{score as number}</div>
                      <div className="qc-bar">
                        <div className="qc-bar-fill" style={{ width: `${score}%`, background: scoreColor(score as number) }} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
              {quality.issues && quality.issues.length > 0 && (
                <div style={{ marginTop: 10 }}>
                  {quality.issues.map((issue, i) => (
                    <div key={i} style={{ fontSize: 12, color: "#dc2626", padding: "4px 0", borderBottom: "1px solid #fee2e2", display: "flex", gap: 6 }}>
                      <span>⚠</span><span>{issue}</span>
                    </div>
                  ))}
                </div>
              )}
              {quality.suggestions && quality.suggestions.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  {quality.suggestions.map((s, i) => (
                    <div key={i} style={{ fontSize: 12, color: "#1d4ed8", padding: "3px 0", display: "flex", gap: 6 }}>
                      <span>💡</span><span>{s}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 发布结果 */}
          {publish && (
            <div className="modal-section">
              <div className="modal-section-title">🚀 发布结果</div>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
                <span className={`badge ${publish.success ? "badge-green" : "badge-red"}`}>
                  {publish.success ? "发布成功" : "发布失败"}
                </span>
                {publish.channel && <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>通道：{publish.channel}</span>}
                {publish.is_draft && <span className="badge badge-yellow">草稿模式</span>}
              </div>
              {publish.note_url && (
                <a href={publish.note_url} target="_blank" rel="noopener noreferrer" style={{ fontSize: 12, color: "var(--blue)", display: "inline-flex", alignItems: "center", gap: 4 }}>
                  🔗 查看笔记
                </a>
              )}
              {publish.attempts && publish.attempts.length > 0 && (
                <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 3 }}>
                  {publish.attempts.map((a, i) => (
                    <div key={i} style={{ fontSize: 11, color: "var(--text-muted)", display: "flex", gap: 6 }}>
                      <span>{a.ok ? "✅" : "❌"}</span>
                      <span style={{ fontWeight: 600 }}>{a.channel}</span>
                      <span>{a.reason}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 状态轨迹 */}
          {history.length > 0 && (
            <div className="modal-section">
              <div className="modal-section-title">📋 执行轨迹</div>
              <div className="state-timeline">
                {history.map((h, i) => {
                  const cfg = stateConfig(h.state)
                  return (
                    <div key={i} className="state-step">
                      <div className="state-dot" style={{ borderColor: cfg.color, color: cfg.color }}>
                        <span style={{ fontSize: 9 }}>●</span>
                      </div>
                      <div className="state-content">
                        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                          <span className="state-name">{cfg.label}</span>
                          <span className="state-time">{fmt(h.at)}</span>
                        </div>
                        {h.detail && Object.keys(h.detail).length > 0 && (
                          <div className="state-detail">
                            {Object.entries(h.detail).slice(0, 4).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(" · ")}
                          </div>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}


// ─── Page: 驾驶舱 Dashboard ───────────────────────────────────────────────────

function DashboardPage({ projectId, status, schedules, sessions, onRunSchedule, onRefresh, busy }: {
  projectId: string; status: Status | null; schedules: Schedule[]; sessions: Session[]
  onRunSchedule: (id: string) => void; onRefresh: () => void; busy: boolean
}) {
  const activeSchedules = schedules.filter(s => s.enabled)
  const successSessions = sessions.filter(s => ["LEARNED", "PUBLISHED"].includes(s.state))
  const pendingSessions = sessions.filter(s => ["APPROVED", "PUBLISH_FAILED"].includes(s.state))
  const avgQuality = sessions.filter(s => s.quality_score !== null).length > 0
    ? Math.round(sessions.filter(s => s.quality_score !== null).reduce((a, s) => a + (s.quality_score || 0), 0) / sessions.filter(s => s.quality_score !== null).length)
    : null

  return (
    <>
      {/* Stats */}
      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-label">活跃任务</div>
          <div className="stat-value">{activeSchedules.length}</div>
          <div className="stat-sub">共 {schedules.length} 个任务</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">本页成功率</div>
          <div className="stat-value" style={{ color: successSessions.length > 0 ? "var(--green)" : "var(--text-primary)" }}>
            {sessions.length > 0 ? Math.round(successSessions.length / sessions.length * 100) : 0}%
          </div>
          <div className="stat-sub">{successSessions.length} / {sessions.length} 条</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">平均质量分</div>
          <div className="stat-value" style={{ color: scoreColor(avgQuality) }}>{avgQuality ?? "—"}</div>
          <div className="stat-sub">Quality Council 评分</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">待确认发布</div>
          <div className="stat-value" style={{ color: pendingSessions.length > 0 ? "var(--blue)" : "var(--text-primary)" }}>
            {pendingSessions.length}
          </div>
          <div className="stat-sub">需要人工操作</div>
        </div>
      </div>

      {/* 待确认提醒 */}
      {pendingSessions.length > 0 && (
        <div style={{ background: "var(--blue-bg)", border: "1px solid var(--blue-border)", borderRadius: "var(--r-md)", padding: "12px 16px", marginBottom: 20, display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ fontSize: 20 }}>⏳</span>
          <div>
            <div style={{ fontSize: 13, fontWeight: 700, color: "#1d4ed8" }}>有 {pendingSessions.length} 条内容等待确认发布</div>
            <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
              {pendingSessions.map(s => s.topic.slice(0, 15)).join("、")}
            </div>
          </div>
        </div>
      )}

      {/* 最近任务 */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <div className="card-title"><span className="card-title-icon">⚡</span>自动驾驶任务</div>
          <button className="btn btn-ghost btn-sm" onClick={onRefresh} disabled={busy}>↻ 刷新</button>
        </div>
        {schedules.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon">📋</div>
            <div className="empty-state-title">暂无任务</div>
            <div className="empty-state-desc">前往「任务管理」创建第一个自动驾驶任务</div>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>任务名称</th>
                  <th>话题</th>
                  <th>状态</th>
                  <th>上次执行</th>
                  <th>下次执行</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {schedules.slice(0, 8).map(s => (
                  <tr key={s.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{s.name}</div>
                      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                        {s.approval_mode === "human" ? "半托管" : "全托管"} · 质量门 ≥{s.min_quality_score}
                      </div>
                    </td>
                    <td style={{ maxWidth: 160 }}>
                      <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontSize: 12 }}>{s.topic}</div>
                    </td>
                    <td>
                      {s.enabled ? (
                        <span className={`badge ${s.last_status === "success" ? "badge-green" : s.last_status.includes("fail") || s.last_status.includes("reject") ? "badge-red" : "badge-blue"}`}>
                          {s.last_status === "success" ? "成功" : s.last_status.includes("fail") ? "失败" : s.last_status.includes("reject") ? "拒绝" : "运行中"}
                        </span>
                      ) : (
                        <span className="badge badge-gray">已暂停</span>
                      )}
                    </td>
                    <td style={{ fontSize: 12, color: "var(--text-muted)" }}>{fmtRelative(s.last_run_at)}</td>
                    <td style={{ fontSize: 12, color: "var(--text-muted)" }}>{fmt(s.next_run_at)}</td>
                    <td>
                      <button className="btn btn-secondary btn-sm" disabled={busy || !s.enabled} onClick={() => onRunSchedule(s.id)}>
                        ▶ 立即执行
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 系统状态 */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
        <div className="card">
          <div className="card-title" style={{ marginBottom: 14 }}><span className="card-title-icon">🔌</span>服务连接状态</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {[
              { label: "小红书 MCP 服务", ok: status?.xhs_mcp_reachable ?? null },
              { label: "小红书账号登录", ok: status?.xhs_mcp_login ?? null },
              { label: "DeepSeek AI", ok: true },
              { label: "Tavily 搜索", ok: true },
            ].map((item, i) => (
              <div key={i} style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <span style={{ fontSize: 13, color: "var(--text-secondary)" }}>{item.label}</span>
                <span className={`badge ${item.ok === true ? "badge-green" : item.ok === false ? "badge-red" : "badge-gray"}`}>
                  <span className={`dot ${item.ok === true ? "dot-green" : item.ok === false ? "dot-red" : "dot-gray"}`} />
                  {item.ok === true ? "正常" : item.ok === false ? "异常" : "未知"}
                </span>
              </div>
            ))}
            {status?.xhs_username && (
              <div style={{ fontSize: 12, color: "var(--text-muted)", paddingTop: 4, borderTop: "1px solid var(--border)" }}>
                登录账号：{status.xhs_username}
              </div>
            )}
          </div>
        </div>
        <div className="card">
          <div className="card-title" style={{ marginBottom: 14 }}><span className="card-title-icon">📊</span>最近会话状态分布</div>
          {sessions.length === 0 ? (
            <div style={{ fontSize: 13, color: "var(--text-muted)", textAlign: "center", padding: "20px 0" }}>暂无会话数据</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {Object.entries(
                sessions.reduce((acc, s) => { acc[s.state] = (acc[s.state] || 0) + 1; return acc }, {} as Record<string, number>)
              ).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([state, count]) => {
                const cfg = stateConfig(state)
                return (
                  <div key={state} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <span style={{ fontSize: 12, color: cfg.color, fontWeight: 600, width: 60, flexShrink: 0 }}>{cfg.label}</span>
                    <div style={{ flex: 1 }}>
                      <ProgressBar value={count / sessions.length * 100} color={cfg.color} />
                    </div>
                    <span style={{ fontSize: 12, color: "var(--text-muted)", width: 24, textAlign: "right" }}>{count}</span>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </>
  )
}


// ─── Page: 任务管理 ───────────────────────────────────────────────────────────

function SchedulesPage({ projectId, schedules, onRefresh, busy, show }: {
  projectId: string; schedules: Schedule[]; onRefresh: () => void; busy: boolean
  show: (msg: string, type?: "success" | "error" | "info") => void
}) {
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ name: "", topic: "", interval_hours: 24, min_quality_score: 70, approval_mode: "auto", publisher_strategy: "auto", use_ai: true })

  async function createSchedule() {
    if (!form.name.trim() || !form.topic.trim()) { show("请填写任务名称和话题", "error"); return }
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/schedules`, {
        method: "POST", body: JSON.stringify({ ...form, enabled: true })
      })
      show("任务已创建", "success")
      setCreating(false)
      setForm({ name: "", topic: "", interval_hours: 24, min_quality_score: 70, approval_mode: "auto", publisher_strategy: "auto", use_ai: true })
      onRefresh()
    } catch (e) { show(`创建失败：${String(e)}`, "error") }
  }

  async function toggleSchedule(s: Schedule) {
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/schedules/${s.id}`, { method: "PATCH", body: JSON.stringify({ enabled: !s.enabled }) })
      onRefresh()
    } catch (e) { show(`操作失败：${String(e)}`, "error") }
  }

  async function deleteSchedule(id: string) {
    if (!confirm("确认删除此任务？")) return
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/schedules/${id}`, { method: "DELETE" })
      show("任务已删除", "success"); onRefresh()
    } catch (e) { show(`删除失败：${String(e)}`, "error") }
  }

  async function runSchedule(id: string) {
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/schedules/${id}/run`, { method: "POST" })
      show("任务已触发执行", "success"); onRefresh()
    } catch (e) { show(`执行失败：${String(e)}`, "error") }
  }

  return (
    <>
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <div className="card-title"><span className="card-title-icon">➕</span>创建新任务</div>
          <button className="btn btn-ghost btn-sm" onClick={() => setCreating(!creating)}>
            {creating ? "收起" : "展开"}
          </button>
        </div>
        {creating && (
          <div>
            <div className="form-row" style={{ gridTemplateColumns: "1fr 2fr", marginBottom: 12 }}>
              <div className="form-group">
                <label className="form-label">任务名称 *</label>
                <input className="input" value={form.name} onChange={e => setForm(f => ({...f, name: e.target.value}))} placeholder="如：每日运营干货" />
              </div>
              <div className="form-group">
                <label className="form-label">内容话题 *</label>
                <input className="input" value={form.topic} onChange={e => setForm(f => ({...f, topic: e.target.value}))} placeholder="如：小红书运营技巧分享，帮助新手快速涨粉" />
              </div>
            </div>
            <div className="form-row" style={{ gridTemplateColumns: "1fr 1fr 1fr 1fr", marginBottom: 16 }}>
              <div className="form-group">
                <label className="form-label">执行间隔（小时）</label>
                <input className="input" type="number" value={form.interval_hours} onChange={e => setForm(f => ({...f, interval_hours: Number(e.target.value)}))} min={1} max={168} />
              </div>
              <div className="form-group">
                <label className="form-label">质量门槛（分）</label>
                <input className="input" type="number" value={form.min_quality_score} onChange={e => setForm(f => ({...f, min_quality_score: Number(e.target.value)}))} min={50} max={100} />
              </div>
              <div className="form-group">
                <label className="form-label">审核模式</label>
                <select className="select" value={form.approval_mode} onChange={e => setForm(f => ({...f, approval_mode: e.target.value}))}>
                  <option value="auto">全托管（自动发布）</option>
                  <option value="human">半托管（人工确认）</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">AI 创作</label>
                <select className="select" value={form.use_ai ? "true" : "false"} onChange={e => setForm(f => ({...f, use_ai: e.target.value === "true"}))}>
                  <option value="true">启用 AI（推荐）</option>
                  <option value="false">模拟模式</option>
                </select>
              </div>
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <button className="btn btn-primary" disabled={busy} onClick={createSchedule}>创建任务</button>
              <button className="btn btn-ghost" onClick={() => setCreating(false)}>取消</button>
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <div className="card-title"><span className="card-title-icon">📋</span>任务列表 <span style={{ fontSize: 12, fontWeight: 400, color: "var(--text-muted)" }}>({schedules.length})</span></div>
          <button className="btn btn-ghost btn-sm" onClick={onRefresh} disabled={busy}>↻ 刷新</button>
        </div>
        {schedules.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon">📋</div>
            <div className="empty-state-title">暂无任务</div>
            <div className="empty-state-desc">点击上方「展开」创建第一个任务</div>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>任务</th>
                  <th>话题</th>
                  <th>配置</th>
                  <th>状态</th>
                  <th>上次 / 下次</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {schedules.map(s => (
                  <tr key={s.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{s.name}</div>
                      <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2 }}>
                        {s.use_ai ? "🤖 AI创作" : "📝 模拟"} · {s.approval_mode === "human" ? "半托管" : "全托管"}
                      </div>
                    </td>
                    <td style={{ maxWidth: 200 }}>
                      <div style={{ fontSize: 12, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.topic}</div>
                    </td>
                    <td>
                      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>每 {s.interval_hours}h</div>
                      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>质量门 ≥{s.min_quality_score}</div>
                    </td>
                    <td>
                      <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        {s.enabled ? (
                          <span className={`badge ${s.last_status === "success" ? "badge-green" : s.last_status.includes("fail") || s.last_status.includes("reject") ? "badge-red" : "badge-blue"}`}>
                            {s.last_status === "success" ? "✓ 成功" : s.last_status.includes("fail") ? "✗ 失败" : s.last_status.includes("reject") ? "✗ 拒绝" : "运行中"}
                          </span>
                        ) : (
                          <span className="badge badge-gray">已暂停</span>
                        )}
                        {s.last_error && <div style={{ fontSize: 10, color: "#dc2626", maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.last_error}</div>}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{fmtRelative(s.last_run_at)}</div>
                      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{fmt(s.next_run_at)}</div>
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: 6 }}>
                        <button className="btn btn-secondary btn-sm" disabled={busy || !s.enabled} onClick={() => runSchedule(s.id)}>▶</button>
                        <button className="btn btn-ghost btn-sm" disabled={busy} onClick={() => toggleSchedule(s)}>{s.enabled ? "暂停" : "启用"}</button>
                        <button className="btn btn-danger btn-sm" disabled={busy} onClick={() => deleteSchedule(s.id)}>删除</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  )
}


// ─── Page: 内容会话 ───────────────────────────────────────────────────────────

function SessionsPage({ projectId, sessions, sessionOffset, sessionHasMore, onPageChange, onSelectSession, onApprove, onDiscard, busy, onRefresh }: {
  projectId: string; sessions: Session[]; sessionOffset: number; sessionHasMore: boolean
  onPageChange: (offset: number) => void; onSelectSession: (s: Session) => void
  onApprove: (id: string) => void; onDiscard: (id: string) => void; busy: boolean; onRefresh: () => void
}) {
  const [filterState, setFilterState] = useState("all")
  const [filterMinQ, setFilterMinQ] = useState(0)

  const filtered = sessions.filter(s =>
    (filterState === "all" || s.state === filterState) &&
    (filterMinQ === 0 || (s.quality_score || 0) >= filterMinQ)
  )

  return (
    <div className="card">
      <div className="card-header">
        <div className="card-title"><span className="card-title-icon">📊</span>内容会话时间线</div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <select className="select" style={{ height: 32, fontSize: 12, width: 120 }} value={filterState} onChange={e => setFilterState(e.target.value)}>
            <option value="all">全部状态</option>
            <option value="LEARNED">已完成</option>
            <option value="APPROVED">待确认</option>
            <option value="REJECTED">已拒绝</option>
            <option value="SKIPPED">已跳过</option>
            <option value="PUBLISH_FAILED">发布失败</option>
          </select>
          <select className="select" style={{ height: 32, fontSize: 12, width: 110 }} value={filterMinQ} onChange={e => setFilterMinQ(Number(e.target.value))}>
            <option value={0}>全部质量</option>
            <option value={80}>≥80分</option>
            <option value={70}>≥70分</option>
            <option value={60}>≥60分</option>
          </select>
          <button className="btn btn-ghost btn-sm" onClick={onRefresh} disabled={busy}>↻</button>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state">
          <div className="empty-state-icon">📭</div>
          <div className="empty-state-title">暂无会话记录</div>
          <div className="empty-state-desc">执行任务后，内容创作过程会在这里显示</div>
        </div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>话题</th>
                <th>状态</th>
                <th>潜力分</th>
                <th>质量分</th>
                <th>触发方式</th>
                <th>时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map(s => (
                <tr key={s.id} style={{ cursor: "pointer" }} onClick={() => onSelectSession(s)}>
                  <td>
                    <div style={{ fontWeight: 600, maxWidth: 200, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.topic}</div>
                    {s.summary && <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2, maxWidth: 200, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.summary}</div>}
                    {s.error && <div style={{ fontSize: 11, color: "#dc2626", marginTop: 2 }}>⚠ {s.error.slice(0, 40)}</div>}
                  </td>
                  <td onClick={e => e.stopPropagation()}><StateBadge state={s.state} /></td>
                  <td>
                    {s.potential_score !== null ? (
                      <span style={{ fontWeight: 700, color: scoreColor(s.potential_score) }}>{s.potential_score}</span>
                    ) : "—"}
                  </td>
                  <td>
                    {s.quality_score !== null ? (
                      <span style={{ fontWeight: 700, color: scoreColor(s.quality_score) }}>{s.quality_score}</span>
                    ) : "—"}
                  </td>
                  <td><span className="badge badge-gray">{s.trigger_mode === "auto" ? "自动" : s.trigger_mode === "manual" ? "手动" : s.trigger_mode}</span></td>
                  <td style={{ fontSize: 12, color: "var(--text-muted)", whiteSpace: "nowrap" }}>{fmtRelative(s.created_at)}</td>
                  <td onClick={e => e.stopPropagation()}>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button className="btn btn-ghost btn-sm" onClick={() => onSelectSession(s)}>详情</button>
                      {(s.state === "APPROVED" || s.state === "PUBLISH_FAILED") && (
                        <>
                          <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => onApprove(s.id)}>发布</button>
                          <button className="btn btn-danger btn-sm" disabled={busy} onClick={() => onDiscard(s.id)}>丢弃</button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: 14, paddingTop: 14, borderTop: "1px solid var(--border)" }}>
        <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
          第 {sessionOffset + 1}–{sessionOffset + sessions.length} 条 · 筛选后 {filtered.length} 条
        </span>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn btn-secondary btn-sm" disabled={busy || sessionOffset <= 0} onClick={() => onPageChange(Math.max(0, sessionOffset - 10))}>← 上页</button>
          <button className="btn btn-secondary btn-sm" disabled={busy || !sessionHasMore} onClick={() => onPageChange(sessionOffset + 10)}>下页 →</button>
        </div>
      </div>
    </div>
  )
}

// ─── Page: 感知层 ─────────────────────────────────────────────────────────────

function PerceptionPage({ projectId, busy, show }: {
  projectId: string; busy: boolean; show: (msg: string, type?: "success" | "error" | "info") => void
}) {
  const [snapshots, setSnapshots] = useState<Snapshot[]>([])
  const [keyword, setKeyword] = useState("小红书运营")
  const [loading, setLoading] = useState(false)

  async function loadSnapshots() {
    try {
      const rows = await api<Snapshot[]>(`/api/projects/${projectId}/xhs-autopilot/perception/snapshots?limit=20`)
      setSnapshots(rows)
    } catch { /* ignore */ }
  }

  useEffect(() => { if (projectId) void loadSnapshots() }, [projectId])

  async function runPerception(endpoint: string, body: object, label: string) {
    setLoading(true)
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/perception/${endpoint}/run`, { method: "POST", body: JSON.stringify(body) })
      show(`${label} 执行完成`, "success")
      await loadSnapshots()
    } catch (e) { show(`执行失败：${String(e)}`, "error") }
    finally { setLoading(false) }
  }

  async function runChain() {
    setLoading(true)
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/intelligence/chain/run`, { method: "POST", body: JSON.stringify({ keyword, limit: 10, use_ai: true }) })
      show("智能链路执行完成", "success")
      await loadSnapshots()
    } catch (e) { show(`执行失败：${String(e)}`, "error") }
    finally { setLoading(false) }
  }

  const kindMeta: Record<string, { label: string; icon: string; color: string }> = {
    feed_scanner:            { label: "信息流扫描", icon: "📡", color: "var(--blue)" },
    search_probe:            { label: "搜索探针",   icon: "🔍", color: "var(--purple)" },
    trend_radar:             { label: "趋势雷达",   icon: "📈", color: "var(--orange)" },
    account_monitor:         { label: "账号监控",   icon: "👤", color: "var(--green)" },
    topic_intelligence_queue:{ label: "选题队列",   icon: "🎯", color: "var(--red)" },
    next_topic_advisor:      { label: "下期顾问",   icon: "💡", color: "var(--yellow)" },
  }

  function renderSnapContent(snap: Snapshot) {
    const out = snap.output_json || {}
    switch (snap.kind) {
      case "feed_scanner": {
        const topics = (out.hot_topics as Array<{topic: string; momentum: number}>) || []
        const structs = (out.trending_structures as Array<{pattern: string; frequency: number}>) || []
        return (
          <div>
            {(out.feed_insights as string) && <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8, lineHeight: 1.5 }}>{String(out.feed_insights)}</div>}
            <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
              {topics.slice(0, 5).map((t, i) => (
                <span key={i} className="snap-tag hot">🔥 {t.topic} {t.momentum}</span>
              ))}
              {structs.slice(0, 3).map((s, i) => (
                <span key={i} className="snap-tag">{s.pattern} ×{s.frequency}</span>
              ))}
            </div>
          </div>
        )
      }
      case "search_probe": {
        const angles = (out.uncovered_angles as string[]) || []
        const pains = (out.audience_pain_points as string[]) || []
        return (
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
              <span style={{ fontSize: 12, fontWeight: 600 }}>饱和度：</span>
              <span className={`badge ${out.saturation_level === "low" ? "badge-green" : out.saturation_level === "high" ? "badge-red" : "badge-yellow"}`}>
                {out.saturation_level === "low" ? "低竞争" : out.saturation_level === "high" ? "高竞争" : "中等"}
              </span>
            </div>
            {angles.length > 0 && <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 4 }}>未覆盖角度：{angles.slice(0, 2).join("、")}</div>}
            {pains.length > 0 && <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>用户痛点：{pains.slice(0, 2).join("、")}</div>}
          </div>
        )
      }
      case "trend_radar": {
        const hot = (out.hot_now as Array<{topic: string; score: number}>) || []
        const rising = (out.rising as Array<{topic: string; score: number}>) || []
        return (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
            {hot.slice(0, 3).map((t, i) => <span key={i} className="snap-tag hot">🔥 {t.topic}</span>)}
            {rising.slice(0, 2).map((t, i) => <span key={i} className="snap-tag rising">↑ {t.topic}</span>)}
          </div>
        )
      }
      case "account_monitor": {
        const score = out.health_score as number
        const traj = out.growth_trajectory as string
        return (
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ textAlign: "center" }}>
              <div style={{ fontSize: 24, fontWeight: 800, color: scoreColor(score) }}>{score}</div>
              <div style={{ fontSize: 10, color: "var(--text-muted)" }}>健康分</div>
            </div>
            <div>
              <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>趋势：{traj || "—"}</div>
              {(out.priority_actions as string[])?.slice(0, 2).map((a, i) => (
                <div key={i} style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2 }}>• {a}</div>
              ))}
            </div>
          </div>
        )
      }
      case "next_topic_advisor": {
        const immediate = (out.immediate as Array<{topic: string}>) || []
        return (
          <div>
            {(out.advisor_insights as string) && <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 6 }}>{String(out.advisor_insights).slice(0, 80)}</div>}
            <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
              {immediate.slice(0, 3).map((t, i) => <span key={i} className="snap-tag evergreen">✅ {t.topic.slice(0, 12)}</span>)}
            </div>
          </div>
        )
      }
      default:
        return <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{snap.query_text || "已执行"}</div>
    }
  }

  return (
    <>
      {/* 操作栏 */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <div className="card-title"><span className="card-title-icon">🔍</span>感知层操作</div>
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "flex-end", flexWrap: "wrap" }}>
          <div className="form-group" style={{ flex: "0 0 200px" }}>
            <label className="form-label">关键词</label>
            <input className="input" value={keyword} onChange={e => setKeyword(e.target.value)} placeholder="如：小红书运营" />
          </div>
          <button className="btn btn-primary" disabled={loading || busy} onClick={runChain}>
            ⚡ 一键运行智能链路
          </button>
          <div className="divider" style={{ width: 1, height: 36, margin: "0 4px" }} />
          <button className="btn btn-secondary btn-sm" disabled={loading} onClick={() => runPerception("feed-scanner", { limit: 10, use_ai: true }, "信息流扫描")}>�� 信息流扫描</button>
          <button className="btn btn-secondary btn-sm" disabled={loading} onClick={() => runPerception("search-probe", { keyword, limit: 10, use_ai: true }, "搜索探针")}>🔍 搜索探针</button>
          <button className="btn btn-secondary btn-sm" disabled={loading} onClick={() => runPerception("trend-radar", { keyword, limit: 10, use_ai: true }, "趋势雷达")}>📈 趋势雷达</button>
          <button className="btn btn-secondary btn-sm" disabled={loading} onClick={() => runPerception("account-monitor", { limit: 30, use_ai: true }, "账号监控")}>👤 账号监控</button>
          <button className="btn btn-secondary btn-sm" disabled={loading} onClick={() => runPerception("next-topic-advisor", { limit: 6, use_ai: true }, "下期顾问")}>💡 下期顾问</button>
        </div>
      </div>

      {/* 快照列表 */}
      <div className="perception-grid">
        {snapshots.length === 0 ? (
          <div className="card" style={{ gridColumn: "1 / -1" }}>
            <div className="empty-state">
              <div className="empty-state-icon">📡</div>
              <div className="empty-state-title">暂无感知数据</div>
              <div className="empty-state-desc">点击上方按钮运行感知层，获取平台实时数据</div>
            </div>
          </div>
        ) : snapshots.map(snap => {
          const meta = kindMeta[snap.kind] || { label: snap.kind, icon: "📊", color: "var(--text-muted)" }
          return (
            <div key={snap.id} className="snap-card">
              <div className="snap-kind">
                <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <span>{meta.icon}</span>
                  <span style={{ color: meta.color }}>{meta.label}</span>
                  {snap.query_text && <span style={{ color: "var(--text-muted)", fontWeight: 400 }}>· {snap.query_text}</span>}
                </span>
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  <span className={`badge ${snap.source === "mcp" ? "badge-green" : "badge-gray"}`} style={{ fontSize: 10 }}>
                    {snap.source === "mcp" ? "真实" : "模拟"}
                  </span>
                  <span style={{ fontSize: 10, color: "var(--text-muted)" }}>{fmtRelative(snap.created_at)}</span>
                </div>
              </div>
              {renderSnapContent(snap)}
              {snap.error && <div style={{ fontSize: 11, color: "#dc2626", marginTop: 6 }}>⚠ {snap.error.slice(0, 60)}</div>}
            </div>
          )
        })}
      </div>
    </>
  )
}


// ─── Page: 知识图谱 ───────────────────────────────────────────────────────────

function KnowledgePage({ projectId, busy, show }: {
  projectId: string; busy: boolean; show: (msg: string, type?: "success" | "error" | "info") => void
}) {
  const [patterns, setPatterns] = useState<Pattern[]>([])
  const [topics, setTopics] = useState<TopicRecord[]>([])
  const [viralArchives, setViralArchives] = useState<ViralArchive[]>([])
  const [commentInsights, setCommentInsights] = useState<CommentInsight[]>([])
  const [accountProfile, setAccountProfile] = useState<AccountProfile | null>(null)
  const [activeTab, setActiveTab] = useState<"patterns" | "topics" | "viral" | "comments" | "account">("patterns")
  const [distillResult, setDistillResult] = useState("")

  async function loadAll() {
    try {
      const [p, t, va, ci, ap] = await Promise.all([
        api<Pattern[]>(`/api/projects/${projectId}/xhs-autopilot/knowledge/patterns?limit=30`),
        api<TopicRecord[]>(`/api/projects/${projectId}/xhs-autopilot/knowledge/topic-records?limit=30`),
        api<ViralArchive[]>(`/api/projects/${projectId}/xhs-autopilot/knowledge/viral-archives?limit=20`),
        api<CommentInsight[]>(`/api/projects/${projectId}/xhs-autopilot/knowledge/comment-insights?limit=30`),
        api<AccountProfile>(`/api/projects/${projectId}/xhs-autopilot/knowledge/account-profile`),
      ])
      setPatterns(p); setTopics(t); setViralArchives(va); setCommentInsights(ci); setAccountProfile(ap)
    } catch { /* ignore */ }
  }

  useEffect(() => { if (projectId) void loadAll() }, [projectId])

  async function runDistill() {
    try {
      const r = await api<Record<string, unknown>>(`/api/projects/${projectId}/xhs-autopilot/learning/pattern-distiller/run?days=30&limit=30`, { method: "POST" })
      setDistillResult(String(r.summary || ""))
      show("模式提炼完成", "success")
      await loadAll()
    } catch (e) { show(`提炼失败：${String(e)}`, "error") }
  }

  const confidenceColor = (c: string) => c === "high" ? "var(--green)" : c === "medium" ? "var(--yellow)" : "var(--text-muted)"
  const insightTypeLabel = (t: string) => ({ pain_point: "痛点", question: "问题", praise: "赞美", suggestion: "建议", general: "普通" }[t] || t)
  const insightTypeColor = (t: string) => ({ pain_point: "badge-red", question: "badge-blue", praise: "badge-green", suggestion: "badge-yellow", general: "badge-gray" }[t] || "badge-gray")

  const tabs = [
    { key: "patterns" as const, label: "爆款模式", count: patterns.length },
    { key: "topics" as const, label: "话题记录", count: topics.length },
    { key: "viral" as const, label: "爆款档案", count: viralArchives.length },
    { key: "comments" as const, label: "评论洞察", count: commentInsights.length },
    { key: "account" as const, label: "账号画像", count: accountProfile?.exists ? 1 : 0 },
  ]

  return (
    <>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
        <div style={{ display: "flex", gap: 4 }}>
          {tabs.map(tab => (
            <button key={tab.key} onClick={() => setActiveTab(tab.key)}
              style={{ padding: "7px 14px", borderRadius: "var(--r-sm)", border: "1px solid", fontSize: 13, fontWeight: 600, cursor: "pointer",
                borderColor: activeTab === tab.key ? "var(--red)" : "var(--border-strong)",
                background: activeTab === tab.key ? "var(--red)" : "var(--surface)",
                color: activeTab === tab.key ? "#fff" : "var(--text-secondary)" }}>
              {tab.label}
              {tab.count > 0 && <span style={{ marginLeft: 6, background: activeTab === tab.key ? "rgba(255,255,255,0.25)" : "var(--surface-2)", borderRadius: 999, padding: "0 5px", fontSize: 11 }}>{tab.count}</span>}
            </button>
          ))}
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {activeTab === "patterns" && <button className="btn btn-primary btn-sm" disabled={busy} onClick={runDistill}>🔬 提炼模式</button>}
          <button className="btn btn-ghost btn-sm" onClick={loadAll}>↻ 刷新</button>
        </div>
      </div>
      {distillResult && <div style={{ background: "var(--green-bg)", border: "1px solid var(--green-border)", borderRadius: "var(--r-md)", padding: "10px 14px", marginBottom: 16, fontSize: 13, color: "#065f46" }}>✅ {distillResult}</div>}
      {activeTab === "patterns" && (
        <div className="card">
          {patterns.length === 0 ? <div className="empty-state"><div className="empty-state-icon">🔬</div><div className="empty-state-title">暂无模式</div><div className="empty-state-desc">运行任务后点击「提炼模式」</div></div> : (
            <div className="table-wrap"><table>
              <thead><tr><th>模式名称</th><th>类型</th><th>平均分</th><th>使用次数</th><th>成功率</th><th>置信度</th><th>状态</th></tr></thead>
              <tbody>{patterns.map(p => (
                <tr key={p.id}>
                  <td style={{ fontWeight: 600 }}>{p.name}</td>
                  <td><span className="badge badge-gray">{p.pattern_type}</span></td>
                  <td><span style={{ fontWeight: 700, color: scoreColor(p.avg_performance_score) }}>{p.avg_performance_score}</span></td>
                  <td>{p.usage_count}</td>
                  <td>{p.usage_count > 0 ? `${Math.round(p.success_count / p.usage_count * 100)}%` : "—"}</td>
                  <td><span style={{ fontSize: 12, fontWeight: 600, color: confidenceColor(p.confidence) }}>{p.confidence}</span></td>
                  <td><span className={`badge ${p.status === "active" ? "badge-green" : p.status === "deprecated" ? "badge-red" : "badge-gray"}`}>{p.status === "active" ? "活跃" : p.status === "deprecated" ? "已废弃" : p.status}</span></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </div>
      )}
      {activeTab === "topics" && (
        <div className="card">
          {topics.length === 0 ? <div className="empty-state"><div className="empty-state-icon">📝</div><div className="empty-state-title">暂无话题记录</div></div> : (
            <div className="table-wrap"><table>
              <thead><tr><th>话题</th><th>使用次数</th><th>平均效果分</th><th>最佳格式</th><th>状态</th><th>关联模式</th></tr></thead>
              <tbody>{topics.map(t => (
                <tr key={t.id}>
                  <td style={{ fontWeight: 600, maxWidth: 200 }}><div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{t.topic_text}</div></td>
                  <td>{t.usage_count}</td>
                  <td><span style={{ fontWeight: 700, color: scoreColor(t.avg_performance_score) }}>{t.avg_performance_score}</span></td>
                  <td>{t.best_format ? <span className="badge badge-blue">{t.best_format}</span> : "—"}</td>
                  <td>{t.should_avoid_until ? <span className="badge badge-red">冷却中</span> : <span className="badge badge-green">可用</span>}</td>
                  <td style={{ fontSize: 11, color: "var(--text-muted)" }}>{t.related_patterns.slice(0, 2).join(", ") || "—"}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </div>
      )}
      {activeTab === "viral" && (
        <div className="card">
          {viralArchives.length === 0 ? <div className="empty-state"><div className="empty-state-icon">🔥</div><div className="empty-state-title">暂无爆款档案</div><div className="empty-state-desc">发布内容后自动归档高互动内容</div></div> : (
            <div className="table-wrap"><table>
              <thead><tr><th>标题</th><th>互动分</th><th>👍</th><th>⭐</th><th>💬</th><th>质量分</th><th>发布时间</th></tr></thead>
              <tbody>{viralArchives.map(va => (
                <tr key={va.id}>
                  <td style={{ fontWeight: 600, maxWidth: 200 }}>
                    <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {va.note_url ? <a href={va.note_url} target="_blank" rel="noopener noreferrer" style={{ color: "var(--blue)" }}>{va.title}</a> : va.title}
                    </div>
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{va.topic.slice(0, 20)}</div>
                  </td>
                  <td><span style={{ fontWeight: 700, color: scoreColor(va.engagement_score) }}>{va.engagement_score}</span></td>
                  <td>{va.liked_count}</td><td>{va.collected_count}</td><td>{va.comment_count}</td>
                  <td>{va.quality_score ? <span style={{ fontWeight: 700, color: scoreColor(va.quality_score) }}>{va.quality_score}</span> : "—"}</td>
                  <td style={{ fontSize: 11, color: "var(--text-muted)" }}>{fmtRelative(va.published_at)}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </div>
      )}
      {activeTab === "comments" && (
        <div className="card">
          {commentInsights.length === 0 ? <div className="empty-state"><div className="empty-state-icon">💬</div><div className="empty-state-title">暂无评论洞察</div></div> : (
            <>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 10, marginBottom: 16 }}>
                {["pain_point", "question", "praise", "suggestion", "general"].map(type => (
                  <div key={type} style={{ textAlign: "center", padding: "10px", background: "var(--surface-2)", borderRadius: "var(--r-md)", border: "1px solid var(--border)" }}>
                    <div style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 4 }}>{insightTypeLabel(type)}</div>
                    <div style={{ fontSize: 22, fontWeight: 800 }}>{commentInsights.filter(c => c.insight_type === type).length}</div>
                  </div>
                ))}
              </div>
              <div className="table-wrap"><table>
                <thead><tr><th>评论内容</th><th>类型</th><th>情感</th><th>👍</th><th>提炼洞察</th></tr></thead>
                <tbody>{commentInsights.slice(0, 20).map(ci => (
                  <tr key={ci.id}>
                    <td style={{ maxWidth: 200, fontSize: 12 }}><div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{ci.comment_text}</div></td>
                    <td><span className={`badge ${insightTypeColor(ci.insight_type)}`}>{insightTypeLabel(ci.insight_type)}</span></td>
                    <td><span className={`badge ${ci.sentiment === "positive" ? "badge-green" : ci.sentiment === "negative" ? "badge-red" : "badge-gray"}`}>{ci.sentiment === "positive" ? "正面" : ci.sentiment === "negative" ? "负面" : "中性"}</span></td>
                    <td>{ci.like_count}</td>
                    <td style={{ fontSize: 12, color: "var(--text-secondary)", maxWidth: 200 }}>{ci.extracted_insight || "—"}</td>
                  </tr>
                ))}</tbody>
              </table></div>
            </>
          )}
        </div>
      )}
      {activeTab === "account" && (
        !accountProfile?.exists ? (
          <div className="card"><div className="empty-state"><div className="empty-state-icon">👤</div><div className="empty-state-title">暂无账号画像</div><div className="empty-state-desc">运行「感知层 → 账号监控」后自动生成</div></div></div>
        ) : (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
            <div className="card">
              <div className="card-title" style={{ marginBottom: 16 }}>基础数据</div>
              <div className="stat-grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
                <div className="stat-card"><div className="stat-label">健康分</div><div className="stat-value" style={{ color: scoreColor(accountProfile.health_score || null) }}>{accountProfile.health_score}</div></div>
                <div className="stat-card"><div className="stat-label">增长趋势</div><div className="stat-value" style={{ fontSize: 18 }}>{accountProfile.growth_trajectory || "—"}</div></div>
                <div className="stat-card"><div className="stat-label">粉丝数</div><div className="stat-value">{accountProfile.fans_count || 0}</div></div>
                <div className="stat-card"><div className="stat-label">笔记数</div><div className="stat-value">{accountProfile.notes_count || 0}</div></div>
              </div>
              <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 10 }}>快照时间：{fmt(accountProfile.snapshot_at)}</div>
            </div>
            <div className="card">
              <div className="card-title" style={{ marginBottom: 16 }}>5维度评分</div>
              {accountProfile.dimension_scores && (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {Object.entries(accountProfile.dimension_scores).map(([dim, score]) => (
                    <div key={dim}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                        <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>{dim}</span>
                        <span style={{ fontSize: 12, fontWeight: 700, color: scoreColor(score as number) }}>{score as number}</span>
                      </div>
                      <ProgressBar value={score as number} color={scoreColor(score as number)} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )
      )}
    </>
  )
}

// ─── Page: 效果分析 ───────────────────────────────────────────────────────────

function AnalyticsPage({ projectId, busy, show }: {
  projectId: string; busy: boolean; show: (msg: string, type?: "success" | "error" | "info") => void
}) {
  const [report, setReport] = useState<Record<string, unknown> | null>(null)
  const [persona, setPersona] = useState<Persona | null>(null)
  const [personaForm, setPersonaForm] = useState({ niche: "", audience: "", tone: "亲切友好", content_style: "干货实操", catchphrases: "", taboo_words: "", content_pillars: "", target_quality_score: 70 })
  const [editingPersona, setEditingPersona] = useState(false)
  const [loading, setLoading] = useState(false)

  async function loadData() {
    setLoading(true)
    try {
      const [r, p] = await Promise.all([
        api<Record<string, unknown>>(`/api/projects/${projectId}/xhs-autopilot/learning/performance-report?days=30`),
        api<Persona>(`/api/projects/${projectId}/xhs-autopilot/persona`),
      ])
      setReport(r)
      setPersona(p)
      if (p.exists) {
        setPersonaForm({
          niche: p.niche || "", audience: p.audience || "", tone: p.tone || "亲切友好",
          content_style: p.content_style || "干货实操", catchphrases: (p.catchphrases || []).join("，"),
          taboo_words: (p.taboo_words || []).join("，"), content_pillars: (p.content_pillars || []).join("，"),
          target_quality_score: p.target_quality_score || 70,
        })
      }
    } catch { /* ignore */ }
    finally { setLoading(false) }
  }

  useEffect(() => { if (projectId) void loadData() }, [projectId])

  async function savePersona() {
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/persona`, {
        method: "PUT",
        body: JSON.stringify({
          niche: personaForm.niche || null, audience: personaForm.audience || null,
          tone: personaForm.tone, content_style: personaForm.content_style,
          catchphrases: personaForm.catchphrases ? personaForm.catchphrases.split(/[，,]/).map(s => s.trim()).filter(Boolean) : [],
          taboo_words: personaForm.taboo_words ? personaForm.taboo_words.split(/[，,]/).map(s => s.trim()).filter(Boolean) : [],
          content_pillars: personaForm.content_pillars ? personaForm.content_pillars.split(/[，,]/).map(s => s.trim()).filter(Boolean) : [],
          target_quality_score: personaForm.target_quality_score,
        })
      })
      show("人设配置已保存", "success")
      setEditingPersona(false)
      await loadData()
    } catch (e) { show(`保存失败：${String(e)}`, "error") }
  }

  async function runPersonaEvolver() {
    try {
      const r = await api<Record<string, unknown>>(`/api/projects/${projectId}/xhs-autopilot/learning/persona-evolver/run`, { method: "POST" })
      show("人设演化分析完成", "success")
      console.log("Persona evolution:", r)
    } catch (e) { show(`分析失败：${String(e)}`, "error") }
  }

  const grade = report?.performance_grade as string
  const gradeColor = { S: "var(--red)", A: "var(--green)", B: "var(--blue)", C: "var(--yellow)", D: "var(--text-muted)" }[grade] || "var(--text-muted)"

  return (
    <>
      {/* 效果概览 */}
      {report && (
        <div style={{ display: "grid", gridTemplateColumns: "auto 1fr 1fr 1fr", gap: 14, marginBottom: 20 }}>
          <div className="stat-card" style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minWidth: 100 }}>
            <div style={{ fontSize: 48, fontWeight: 900, color: gradeColor, letterSpacing: -2 }}>{grade || "—"}</div>
            <div className="stat-label">效果等级</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">总会话数</div>
            <div className="stat-value">{String(report.total_sessions || 0)}</div>
            <div className="stat-sub">近30天</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">发布成功率</div>
            <div className="stat-value" style={{ color: Number(report.success_rate) >= 70 ? "var(--green)" : "var(--yellow)" }}>{String(report.success_rate || 0)}%</div>
            <div className="stat-sub">LEARNED / 总会话</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">平均质量分</div>
            <div className="stat-value" style={{ color: scoreColor(Number(report.avg_quality_score) || null) }}>{String(report.avg_quality_score || 0)}</div>
            <div className="stat-sub">Quality Council 均分</div>
          </div>
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14, marginBottom: 20 }}>
        {/* 最佳格式 */}
        <div className="card">
          <div className="card-title" style={{ marginBottom: 14 }}>📊 最佳内容格式</div>
          {(report?.top_formats as Array<{ format: string; avg_score: number; count: number }>)?.length > 0 ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {(report!.top_formats as Array<{ format: string; avg_score: number; count: number }>).map((f, i) => (
                <div key={i}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                    <span style={{ fontSize: 13, fontWeight: 600 }}>{f.format}</span>
                    <div style={{ display: "flex", gap: 10 }}>
                      <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{f.count}次</span>
                      <span style={{ fontSize: 12, fontWeight: 700, color: scoreColor(f.avg_score) }}>{f.avg_score}分</span>
                    </div>
                  </div>
                  <ProgressBar value={f.avg_score} color={scoreColor(f.avg_score)} />
                </div>
              ))}
            </div>
          ) : <div style={{ fontSize: 13, color: "var(--text-muted)", textAlign: "center", padding: "20px 0" }}>暂无数据</div>}
        </div>

        {/* AI 洞察 */}
        <div className="card">
          <div className="card-title" style={{ marginBottom: 14 }}>💡 AI 效果洞察</div>
          {(report?.insights as string[])?.length > 0 ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {(report!.insights as string[]).map((ins, i) => (
                <div key={i} style={{ display: "flex", gap: 8, padding: "8px 10px", background: "var(--surface-2)", borderRadius: "var(--r-sm)", fontSize: 13 }}>
                  <span>•</span><span style={{ color: "var(--text-secondary)" }}>{ins}</span>
                </div>
              ))}
            </div>
          ) : <div style={{ fontSize: 13, color: "var(--text-muted)", textAlign: "center", padding: "20px 0" }}>暂无洞察</div>}
          <button className="btn btn-ghost btn-sm" style={{ marginTop: 12 }} disabled={loading} onClick={loadData}>↻ 刷新报告</button>
        </div>
      </div>

      {/* 人设配置 */}
      <div className="card">
        <div className="card-header">
          <div className="card-title"><span className="card-title-icon">🎭</span>账号人设配置</div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="btn btn-ghost btn-sm" disabled={busy} onClick={runPersonaEvolver}>🧬 AI演化建议</button>
            <button className="btn btn-secondary btn-sm" onClick={() => setEditingPersona(!editingPersona)}>{editingPersona ? "取消" : "编辑"}</button>
          </div>
        </div>

        {!editingPersona && persona ? (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 12 }}>
            {[
              { label: "账号定位", value: persona.niche || "未设置" },
              { label: "目标受众", value: persona.audience || "未设置" },
              { label: "语气风格", value: persona.tone || "亲切友好" },
              { label: "内容风格", value: persona.content_style || "干货实操" },
              { label: "价值主张", value: persona.value_proposition || "未设置" },
              { label: "质量门槛", value: `${persona.target_quality_score || 70}分` },
            ].map((item, i) => (
              <div key={i} style={{ padding: "10px 12px", background: "var(--surface-2)", borderRadius: "var(--r-md)", border: "1px solid var(--border)" }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 4 }}>{item.label}</div>
                <div style={{ fontSize: 13, fontWeight: 600 }}>{item.value}</div>
              </div>
            ))}
            {(persona.catchphrases || []).length > 0 && (
              <div style={{ gridColumn: "1 / -1", padding: "10px 12px", background: "var(--surface-2)", borderRadius: "var(--r-md)", border: "1px solid var(--border)" }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 6 }}>固定口头语</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                  {(persona.catchphrases || []).map((c, i) => <span key={i} className="badge badge-blue">{c}</span>)}
                </div>
              </div>
            )}
            {(persona.taboo_words || []).length > 0 && (
              <div style={{ gridColumn: "1 / -1", padding: "10px 12px", background: "var(--surface-2)", borderRadius: "var(--r-md)", border: "1px solid var(--border)" }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 6 }}>禁忌词</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                  {(persona.taboo_words || []).map((w, i) => <span key={i} className="badge badge-red">{w}</span>)}
                </div>
              </div>
            )}
          </div>
        ) : editingPersona ? (
          <div>
            <div className="form-row" style={{ gridTemplateColumns: "1fr 1fr", marginBottom: 12 }}>
              <div className="form-group"><label className="form-label">账号定位</label><input className="input" value={personaForm.niche} onChange={e => setPersonaForm(f => ({...f, niche: e.target.value}))} placeholder="如：小红书运营干货" /></div>
              <div className="form-group"><label className="form-label">目标受众</label><input className="input" value={personaForm.audience} onChange={e => setPersonaForm(f => ({...f, audience: e.target.value}))} placeholder="如：想做小红书的新手博主" /></div>
            </div>
            <div className="form-row" style={{ gridTemplateColumns: "1fr 1fr 1fr", marginBottom: 12 }}>
              <div className="form-group">
                <label className="form-label">语气风格</label>
                <select className="select" value={personaForm.tone} onChange={e => setPersonaForm(f => ({...f, tone: e.target.value}))}>
                  {["亲切友好", "专业权威", "幽默轻松", "严肃理性", "感性共情"].map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">内容风格</label>
                <select className="select" value={personaForm.content_style} onChange={e => setPersonaForm(f => ({...f, content_style: e.target.value}))}>
                  {["干货实操", "故事叙述", "数据分析", "观点输出", "问答互动"].map(s => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div className="form-group"><label className="form-label">质量门槛（分）</label><input className="input" type="number" value={personaForm.target_quality_score} onChange={e => setPersonaForm(f => ({...f, target_quality_score: Number(e.target.value)}))} min={50} max={100} /></div>
            </div>
            <div className="form-row" style={{ gridTemplateColumns: "1fr 1fr 1fr", marginBottom: 16 }}>
              <div className="form-group"><label className="form-label">固定口头语（逗号分隔）</label><input className="input" value={personaForm.catchphrases} onChange={e => setPersonaForm(f => ({...f, catchphrases: e.target.value}))} placeholder="如：姐妹们，干货来了" /></div>
              <div className="form-group"><label className="form-label">禁忌词（逗号分隔）</label><input className="input" value={personaForm.taboo_words} onChange={e => setPersonaForm(f => ({...f, taboo_words: e.target.value}))} placeholder="如：最好，绝对，第一" /></div>
              <div className="form-group"><label className="form-label">内容支柱（逗号分隔）</label><input className="input" value={personaForm.content_pillars} onChange={e => setPersonaForm(f => ({...f, content_pillars: e.target.value}))} placeholder="如：运营技巧，涨粉方法" /></div>
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <button className="btn btn-primary" disabled={busy} onClick={savePersona}>保存人设</button>
              <button className="btn btn-ghost" onClick={() => setEditingPersona(false)}>取消</button>
            </div>
          </div>
        ) : (
          <div style={{ fontSize: 13, color: "var(--text-muted)", textAlign: "center", padding: "20px 0" }}>点击「编辑」配置账号人设，人设会注入到 AI 创作和质量评审中</div>
        )}
      </div>
    </>
  )
}

// ─── Page: 爆款复刻 ───────────────────────────────────────────────────────────

function ViralCopyPage({ projectId, busy, show }: {
  projectId: string; busy: boolean; show: (msg: string, type?: "success" | "error" | "info") => void
}) {
  const [sourceUrl, setSourceUrl] = useState("")
  const [targetTopic, setTargetTopic] = useState("")
  const [strategy, setStrategy] = useState("style-only")
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [loading, setLoading] = useState(false)

  async function runViralCopy() {
    if (!sourceUrl.trim() || !targetTopic.trim()) { show("请填写竞品URL和目标话题", "error"); return }
    setLoading(true)
    try {
      const res = await api<Record<string, unknown>>(`/api/projects/${projectId}/xhs-autopilot/viral-copy/execute`, {
        method: "POST", body: JSON.stringify({ source_url: sourceUrl, target_topic: targetTopic, strategy })
      })
      setResult(res)
      show("爆款复刻完成！", "success")
    } catch (e) { show(`复刻失败：${String(e)}`, "error") }
    finally { setLoading(false) }
  }

  const draft = result?.draft as Record<string, unknown> | undefined
  const analysis = result?.analysis as Record<string, unknown> | undefined

  return (
    <>
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-title" style={{ marginBottom: 16 }}><span className="card-title-icon">🔥</span>爆款复刻工作流</div>
        <div style={{ background: "var(--surface-2)", border: "1px solid var(--border)", borderRadius: "var(--r-md)", padding: "12px 14px", marginBottom: 16, fontSize: 12, color: "var(--text-secondary)" }}>
          <strong>工作流：</strong>提取竞品内容 → AI深度解析（标题公式/内容骨架/爆款原因）→ 选择复刻策略 → 生成风格化变体 → 写入PatternLibrary
        </div>
        <div className="form-row" style={{ gridTemplateColumns: "2fr 1fr 1fr", marginBottom: 14 }}>
          <div className="form-group">
            <label className="form-label">竞品帖子 URL 或 Note ID *</label>
            <input className="input" value={sourceUrl} onChange={e => setSourceUrl(e.target.value)} placeholder="https://www.xiaohongshu.com/explore/xxx 或 note_id" />
          </div>
          <div className="form-group">
            <label className="form-label">目标话题 *</label>
            <input className="input" value={targetTopic} onChange={e => setTargetTopic(e.target.value)} placeholder="如：小红书运营技巧" />
          </div>
          <div className="form-group">
            <label className="form-label">复刻策略</label>
            <select className="select" value={strategy} onChange={e => setStrategy(e.target.value)}>
              <option value="style-only">风格复刻（换话题，风险最低）</option>
              <option value="tight">紧密复刻（换措辞）</option>
              <option value="series">系列延伸</option>
            </select>
          </div>
        </div>
        <button className="btn btn-primary" disabled={loading || busy || !sourceUrl || !targetTopic} onClick={runViralCopy}>
          🚀 开始复刻
        </button>
      </div>

      {result && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
          {/* 爆款解析 */}
          {analysis && (
            <div className="card">
              <div className="card-title" style={{ marginBottom: 14 }}>🔍 爆款深度解析</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {[
                  { label: "标题公式", value: String(analysis.title_formula || "—") },
                  { label: "钩子结构", value: String(analysis.hook_structure || "—") },
                  { label: "内容骨架", value: String(analysis.content_skeleton || "—") },
                  { label: "CTA类型", value: String(analysis.cta_type || "—") },
                ].map((item, i) => (
                  <div key={i} style={{ padding: "8px 10px", background: "var(--surface-2)", borderRadius: "var(--r-sm)" }}>
                    <div style={{ fontSize: 11, fontWeight: 600, color: "var(--text-muted)", marginBottom: 2 }}>{item.label}</div>
                    <div style={{ fontSize: 13 }}>{item.value}</div>
                  </div>
                ))}
                {(analysis.viral_reason as string[])?.length > 0 && (
                  <div style={{ padding: "8px 10px", background: "var(--yellow-bg)", borderRadius: "var(--r-sm)", border: "1px solid var(--yellow-border)" }}>
                    <div style={{ fontSize: 11, fontWeight: 600, color: "#92400e", marginBottom: 4 }}>爆款原因</div>
                    {(analysis.viral_reason as string[]).map((r, i) => <div key={i} style={{ fontSize: 12, color: "#92400e" }}>• {r}</div>)}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 复刻草稿 */}
          {draft && (
            <div className="card">
              <div className="card-header">
                <div className="card-title">✅ 复刻草稿</div>
                <span className="badge badge-blue">{String(draft.strategy || strategy)}</span>
              </div>
              <div style={{ background: "var(--surface-2)", border: "1px solid var(--border)", borderRadius: "var(--r-md)", padding: "14px 16px" }}>
                <div style={{ fontSize: 15, fontWeight: 700, marginBottom: 8 }}>{String(draft.title || "")}</div>
                <div style={{ fontSize: 13, color: "var(--text-secondary)", lineHeight: 1.7, whiteSpace: "pre-wrap", marginBottom: 10 }}>{String(draft.body || "")}</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                  {((draft.tags as string[]) || []).map((tag, i) => <span key={i} className="badge badge-blue">{tag}</span>)}
                </div>
              </div>
              {(result.pattern_saved as boolean) && (
                <div style={{ fontSize: 12, color: "var(--green)", marginTop: 10 }}>✅ 已写入 PatternLibrary</div>
              )}
            </div>
          )}
        </div>
      )}
    </>
  )
}

// ─── Main App ─────────────────────────────────────────────────────────────────

type Page = "dashboard" | "schedules" | "sessions" | "perception" | "knowledge" | "analytics" | "viral"

export default function App() {
  const [page, setPage] = useState<Page>("dashboard")
  const [projects, setProjects] = useState<Project[]>([])
  const [projectId, setProjectId] = useState("")
  const [status, setStatus] = useState<Status | null>(null)
  const [schedules, setSchedules] = useState<Schedule[]>([])
  const [sessions, setSessions] = useState<Session[]>([])
  const [sessionOffset, setSessionOffset] = useState(0)
  const [sessionHasMore, setSessionHasMore] = useState(false)
  const [busy, setBusy] = useState(false)
  const [selectedSession, setSelectedSession] = useState<Session | null>(null)
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null)
  const [workerStatus, setWorkerStatus] = useState<WorkerStatus | null>(null)
  const [alerts, setAlerts] = useState<Alert[]>([])
  const { show, ToastEl } = useToast()

  // ─── Data Loading ─────────────────────────────────────────────────────────

  async function ensureLogin() {
    if (getToken()) return
    const data = await api<{ access_token: string }>("/api/auth/dev-login", { method: "POST" })
    setToken(data.access_token)
  }

  async function loadBase() {
    if (!projectId) return
    const [st, sch] = await Promise.all([
      api<Status>(`/api/projects/${projectId}/xhs-autopilot/status?include_publishers=true`),
      api<Schedule[]>(`/api/projects/${projectId}/xhs-autopilot/schedules?limit=120&include_advisor=false`),
    ])
    setStatus(st)
    setSchedules(sch)
  }

  async function loadSessions(offset: number) {
    if (!projectId) return
    const rows = await api<Session[]>(`/api/projects/${projectId}/xhs-autopilot/sessions?limit=10&offset=${offset}`)
    setSessions(rows)
    setSessionHasMore(rows.length >= 10)
  }

  async function refreshAll(offset = sessionOffset) {
    if (!projectId) return
    setBusy(true)
    try { await Promise.all([loadBase(), loadSessions(offset)]) }
    catch (e) { show(`刷新失败：${String(e)}`, "error") }
    finally { setBusy(false) }
  }

  async function loadSystemStatus() {
    try {
      const [ai, worker, al] = await Promise.all([
        api<AIStatus>("/api/ai/status"),
        api<WorkerStatus>("/api/worker/status"),
        api<Alert[]>("/api/alerts?limit=5"),
      ])
      setAiStatus(ai); setWorkerStatus(worker); setAlerts(al)
    } catch { /* ignore */ }
  }

  // ─── Init ─────────────────────────────────────────────────────────────────

  useEffect(() => {
    ;(async () => {
      try {
        await ensureLogin()
        const rows = await api<Project[]>("/api/projects")
        setProjects(rows)
        if (rows[0]?.id) setProjectId(rows[0].id)
      } catch (e) { show(`初始化失败：${String(e)}`, "error") }
    })()
  }, [])

  useEffect(() => { setSessionOffset(0) }, [projectId])

  useEffect(() => {
    if (!projectId) return
    void refreshAll(sessionOffset)
    void loadSystemStatus()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, sessionOffset])

  // WebSocket
  useEffect(() => {
    if (!projectId) return
    let ws: WebSocket | null = null
    let pingInterval: ReturnType<typeof setInterval> | null = null
    let reconnectTimeout: ReturnType<typeof setTimeout> | null = null
    function connect() {
      ws = new WebSocket(`ws://localhost:8000/ws/events`)
      ws.onopen = () => { pingInterval = setInterval(() => ws?.send("ping"), 20000) }
      ws.onmessage = (e) => {
        try {
          const msg = JSON.parse(e.data)
          if (msg.type === "session_completed" && msg.data?.project_id === projectId) {
            void refreshAll(sessionOffset)
            void loadSystemStatus()
          }
        } catch { /* ignore */ }
      }
      ws.onclose = () => { if (pingInterval) clearInterval(pingInterval); reconnectTimeout = setTimeout(connect, 5000) }
      ws.onerror = () => ws?.close()
    }
    connect()
    return () => { if (pingInterval) clearInterval(pingInterval); if (reconnectTimeout) clearTimeout(reconnectTimeout); ws?.close() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId])

  // ─── Actions ──────────────────────────────────────────────────────────────

  async function runSchedule(id: string) {
    setBusy(true)
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/schedules/${id}/run`, { method: "POST" })
      show("任务已触发执行", "success")
      await refreshAll(sessionOffset)
    } catch (e) { show(`执行失败：${String(e)}`, "error") }
    finally { setBusy(false) }
  }

  async function approvePublish(id: string) {
    setBusy(true)
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/sessions/${id}/approve-publish`, { method: "POST" })
      show("已确认发布", "success")
      await refreshAll(sessionOffset)
    } catch (e) { show(`发布失败：${String(e)}`, "error") }
    finally { setBusy(false) }
  }

  async function discardSession(id: string) {
    setBusy(true)
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/sessions/${id}/discard`, { method: "POST" })
      show("会话已丢弃", "success")
      await refreshAll(sessionOffset)
    } catch (e) { show(`操作失败：${String(e)}`, "error") }
    finally { setBusy(false) }
  }

  async function mockLogin() {
    setBusy(true)
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/login/qrcode`)
      await refreshAll(sessionOffset)
      show("登录成功", "success")
    } catch (e) { show(`登录失败：${String(e)}`, "error") }
    finally { setBusy(false) }
  }

  async function logout() {
    setBusy(true)
    try {
      await api(`/api/projects/${projectId}/xhs-autopilot/login/cookies`, { method: "DELETE" })
      await refreshAll(sessionOffset)
    } catch (e) { show(`退出失败：${String(e)}`, "error") }
    finally { setBusy(false) }
  }

  // ─── Sidebar Nav ──────────────────────────────────────────────────────────

  const pendingCount = sessions.filter(s => ["APPROVED", "PUBLISH_FAILED"].includes(s.state)).length
  const errorAlerts = alerts.filter(a => a.level === "error").length

  const navItems: Array<{ key: Page; icon: string; label: string; badge?: number; badgeWarn?: boolean }> = [
    { key: "dashboard",   icon: "⚡", label: "驾驶舱" },
    { key: "schedules",   icon: "📋", label: "任务管理" },
    { key: "sessions",    icon: "📊", label: "内容会话", badge: pendingCount },
    { key: "perception",  icon: "🔍", label: "感知层" },
    { key: "knowledge",   icon: "🗺", label: "知识图谱" },
    { key: "analytics",   icon: "📈", label: "效果分析" },
    { key: "viral",       icon: "🔥", label: "爆款复刻" },
  ]

  const pageTitles: Record<Page, { title: string; subtitle: string }> = {
    dashboard:  { title: "驾驶舱", subtitle: "系统概览与快速操作" },
    schedules:  { title: "任务管理", subtitle: "创建和管理自动驾驶任务" },
    sessions:   { title: "内容会话", subtitle: "查看 AI 创作全链路执行记录" },
    perception: { title: "感知层", subtitle: "平台数据感知 · FeedScanner · SearchProbe · TrendRadar" },
    knowledge:  { title: "知识图谱", subtitle: "爆款模式库 · 话题记录 · 评论洞察 · 账号画像" },
    analytics:  { title: "效果分析", subtitle: "内容效果复盘 · 人设配置 · AI演化建议" },
    viral:      { title: "爆款复刻", subtitle: "竞品分析 · AI深度解析 · 风格化变体生成" },
  }

  const currentPage = pageTitles[page]

  return (
    <div className="app-shell">
      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div className="sidebar-logo-mark">
            <div className="sidebar-logo-icon">🌸</div>
            <div>
              <div className="sidebar-logo-text">XHS AI OS</div>
              <div className="sidebar-logo-sub">智能运营系统 v2</div>
            </div>
          </div>
        </div>

        {/* Project Selector */}
        <div style={{ padding: "10px 12px", borderBottom: "1px solid var(--sidebar-border)" }}>
          <select
            value={projectId}
            onChange={e => setProjectId(e.target.value)}
            style={{ width: "100%", background: "rgba(255,255,255,0.06)", border: "1px solid rgba(255,255,255,0.1)", borderRadius: "var(--r-sm)", color: "#fff", padding: "6px 8px", fontSize: 12, cursor: "pointer" }}>
            {projects.map(p => <option key={p.id} value={p.id} style={{ background: "#1a1a2e" }}>{p.name}</option>)}
          </select>
        </div>

        <div className="sidebar-section">
          <div className="sidebar-section-label">主功能</div>
          {navItems.map(item => (
            <button key={item.key} className={`sidebar-nav-item ${page === item.key ? "active" : ""}`} onClick={() => setPage(item.key)}>
              <span className="sidebar-nav-icon">{item.icon}</span>
              <span>{item.label}</span>
              {item.badge && item.badge > 0 && <span className="sidebar-badge">{item.badge}</span>}
            </button>
          ))}
        </div>

        <div className="sidebar-footer">
          {/* AI Status */}
          <div className="sidebar-status-row">
            <div className="sidebar-status-dot" style={{ background: aiStatus?.is_configured ? "var(--green)" : "#dc2626" }} />
            <span className="sidebar-status-label">
              {aiStatus?.is_configured ? `AI ✓ ${aiStatus.total_calls}次` : "AI 未配置"}
            </span>
          </div>
          {/* Worker Status */}
          <div className="sidebar-status-row">
            <div className="sidebar-status-dot" style={{ background: (workerStatus?.workers_online || 0) > 0 ? "var(--green)" : "var(--yellow)" }} />
            <span className="sidebar-status-label">
              Worker {(workerStatus?.workers_online || 0) > 0 ? `×${workerStatus!.workers_online}` : "离线"}
            </span>
          </div>
          {/* XHS Login */}
          <div className="sidebar-status-row" style={{ cursor: "pointer" }} onClick={() => status?.xhs_mcp_login ? logout() : mockLogin()}>
            <div className="sidebar-status-dot" style={{ background: status?.xhs_mcp_login ? "var(--green)" : "#dc2626" }} />
            <span className="sidebar-status-label" style={{ color: status?.xhs_mcp_login ? "rgba(255,255,255,0.7)" : "#f87171" }}>
              {status?.xhs_mcp_login ? `已登录 ${status.xhs_username || ""}` : "点击登录小红书"}
            </span>
          </div>
          {/* Alerts */}
          {errorAlerts > 0 && (
            <div className="sidebar-status-row" style={{ cursor: "pointer" }} onClick={() => { api("/api/alerts", { method: "DELETE" }); setAlerts([]) }}>
              <div className="sidebar-status-dot" style={{ background: "#dc2626" }} />
              <span className="sidebar-status-label" style={{ color: "#f87171" }}>{errorAlerts}个错误告警</span>
            </div>
          )}
        </div>
      </aside>

      {/* Main */}
      <main className="main-content">
        <header className="page-header">
          <div>
            <div className="page-title">{currentPage.title}</div>
            <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 1 }}>{currentPage.subtitle}</div>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            {page === "dashboard" && (
              <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => refreshAll(sessionOffset)}>↻ 刷新</button>
            )}
          </div>
        </header>

        <div className="page-body">
          {page === "dashboard" && (
            <DashboardPage projectId={projectId} status={status} schedules={schedules} sessions={sessions}
              onRunSchedule={runSchedule} onRefresh={() => refreshAll(sessionOffset)} busy={busy} />
          )}
          {page === "schedules" && (
            <SchedulesPage projectId={projectId} schedules={schedules}
              onRefresh={() => refreshAll(sessionOffset)} busy={busy} show={show} />
          )}
          {page === "sessions" && (
            <SessionsPage projectId={projectId} sessions={sessions} sessionOffset={sessionOffset}
              sessionHasMore={sessionHasMore} onPageChange={offset => { setSessionOffset(offset); void loadSessions(offset) }}
              onSelectSession={setSelectedSession} onApprove={approvePublish} onDiscard={discardSession}
              busy={busy} onRefresh={() => refreshAll(sessionOffset)} />
          )}
          {page === "perception" && <PerceptionPage projectId={projectId} busy={busy} show={show} />}
          {page === "knowledge" && <KnowledgePage projectId={projectId} busy={busy} show={show} />}
          {page === "analytics" && <AnalyticsPage projectId={projectId} busy={busy} show={show} />}
          {page === "viral" && <ViralCopyPage projectId={projectId} busy={busy} show={show} />}
        </div>
      </main>

      {/* Session Modal */}
      {selectedSession && (
        <SessionModal session={selectedSession} onClose={() => setSelectedSession(null)}
          onApprove={approvePublish} onDiscard={discardSession} busy={busy} />
      )}

      {ToastEl}
    </div>
  )
}
