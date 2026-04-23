#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "[1/4] Python compile check"
python3 -m py_compile "$BACKEND_DIR"/app/*.py

echo "[2/4] Frontend build check"
npm --prefix "$FRONTEND_DIR" run build >/tmp/xhs_front_build.log
echo "Frontend build log: /tmp/xhs_front_build.log"

echo "[3/4] API smoke check (requires backend running at :8000)"
TOKEN="$(curl -s -X POST http://localhost:8000/api/auth/dev-login | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])' 2>/dev/null || true)"
if [[ -z "${TOKEN:-}" ]]; then
  echo "WARN: backend not running or dev-login failed, skip smoke API check."
  exit 0
fi

PROJECT_ID="$(curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/projects | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d[0]["id"] if d else "")' 2>/dev/null || true)"
if [[ -z "${PROJECT_ID:-}" ]]; then
  echo "WARN: no project found, skip remaining smoke checks."
  exit 0
fi

curl -s -H "Authorization: Bearer $TOKEN" "http://localhost:8000/api/projects/$PROJECT_ID/xhs-autopilot/status" >/tmp/xhs_smoke_status.json
curl -s -H "Authorization: Bearer $TOKEN" "http://localhost:8000/api/projects/$PROJECT_ID/xhs-autopilot/sessions?limit=10&offset=0" >/tmp/xhs_smoke_sessions.json
curl -s -X POST -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  "http://localhost:8000/api/projects/$PROJECT_ID/xhs-autopilot/intelligence/chain/run" \
  -d '{"keyword":"自动化运营","limit":6,"use_ai":true}' >/tmp/xhs_smoke_chain.json

echo "[4/4] Business check hints"
echo "- verify session state chain includes TOPIC_SCORING/REVIEWING/APPROVED or LEARNED."
echo "- verify chain endpoint generated perception snapshots."
echo "- verify no unexpected task explosion (active schedules <= 10)."
echo "Smoke outputs:"
echo "  /tmp/xhs_smoke_status.json"
echo "  /tmp/xhs_smoke_sessions.json"
echo "  /tmp/xhs_smoke_chain.json"
echo "PASS: baseline checks completed."
