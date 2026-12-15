#!/usr/bin/env bash
# Smoke-test the LARP backend. Requires the stack to be running.
# Usage: ./smoke.sh [BASE_URL] [ADMIN_PASSWORD]
#   BASE_URL defaults to http://localhost:8000 (dev docker compose)
#   ADMIN_PASSWORD defaults to $ADMIN_PASS env var or admin123

set -euo pipefail

BASE=${1:-${BASE_URL:-http://localhost:8000}}
ADMIN_PASS=${2:-${ADMIN_PASS:-admin123}}

ok() { echo "  OK: $1"; }
fail() { echo "  FAIL: $1"; exit 1; }

echo "=== [1/4] health ==="
HEALTH=$(curl -sf "$BASE/health") || fail "health endpoint unreachable"
echo "$HEALTH" | python3 -m json.tool
echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); assert d['status']=='ok'" || fail "status != ok"
ok "health"

echo "=== [2/4] login as admin ==="
LOGIN=$(curl -sf -X POST "$BASE/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"$ADMIN_PASS\",\"platform\":\"web-admin\"}") \
  || fail "login request failed"
TOKEN=$(echo "$LOGIN" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])") \
  || fail "no access_token in login response"
ok "token obtained"

echo "=== [3/4] messages list ==="
MSGS=$(curl -sf -H "Authorization: Bearer $TOKEN" "$BASE/admin/messages?limit=5") \
  || fail "GET /admin/messages failed"
COUNT=$(echo "$MSGS" | python3 -c "import sys,json; print(len(json.load(sys.stdin)))")
ok "$COUNT messages returned"

echo "=== [4/4] admin panel (admin-vite) HTML ==="
CODE=$(curl -so /dev/null -w "%{http_code}" "$BASE/admin-ng/")
[ "$CODE" = "200" ] || fail "admin-ng returned HTTP $CODE"
ok "admin panel loads (HTTP 200)"

echo ""
echo "ALL CHECKS PASSED — backend is healthy at $BASE"
