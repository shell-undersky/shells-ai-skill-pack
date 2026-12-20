#!/usr/bin/env bash
# Smoke-test the LARP backend. The stack must be running.
# Usage: ./smoke.sh [BASE_URL] [ADMIN_PASSWORD]
#   BASE_URL  http://localhost:8000 (default, backend directly) or a server behind nginx,
#             with /api at the end: https://stage.larp-library.com/api
#   password  $ADMIN_PASS is safer than the argument (no shell history). Default admin123 only for
#             localhost; for a server without a password the login and messages checks are skipped.

set -euo pipefail

BASE=${1:-${BASE_URL:-http://localhost:8000}}
BASE=${BASE%/}
ADMIN_PASS=${2:-${ADMIN_PASS:-}}
case "$BASE" in
  http://localhost*|http://127.0.0.1*) ADMIN_PASS=${ADMIN_PASS:-admin123} ;;
esac
# nginx serves the admin panel at /admin/ next to /api; the backend itself at /admin-ng/
case "$BASE" in
  */api) ADMIN_URL="${BASE%/api}/admin/" ;;
  *)     ADMIN_URL="$BASE/admin-ng/" ;;
esac

ok() { echo "  OK: $1"; }
fail() { echo "  FAIL: $1"; exit 1; }

echo "=== [1/4] health ==="
HEALTH=$(curl -sf "$BASE/health") || fail "health endpoint unreachable"
echo "$HEALTH" | python3 -m json.tool
echo "$HEALTH" | python3 -c "import sys,json; d=json.load(sys.stdin); assert d['status']=='ok'" || fail "status != ok"
ok "health"

if [[ -n "$ADMIN_PASS" ]]; then
echo "=== [2/4] login as admin ==="
BODY=$(ADMIN_PASS="$ADMIN_PASS" python3 -c 'import json,os; print(json.dumps({"username":"admin","password":os.environ["ADMIN_PASS"],"platform":"web-admin"}))')
LOGIN=$(curl -sf -X POST "$BASE/auth/login" \
  -H "Content-Type: application/json" \
  --data-binary @- <<<"$BODY") \
  || fail "login request failed"
TOKEN=$(echo "$LOGIN" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])") \
  || fail "no access_token in login response"
ok "token obtained"

echo "=== [3/4] messages list ==="
MSGS=$(curl -sf -H "Authorization: Bearer $TOKEN" "$BASE/admin/messages?limit=5") \
  || fail "GET /admin/messages failed"
COUNT=$(echo "$MSGS" | python3 -c "import sys,json; print(len(json.load(sys.stdin)))")
ok "$COUNT messages returned"
else
  echo "=== [2/4], [3/4] SKIPPED: no ADMIN_PASS, login and messages not checked ==="
fi

echo "=== [4/4] admin panel (admin-vite) HTML ==="
CODE=$(curl -so /dev/null -w "%{http_code}" "$ADMIN_URL") || true
[ "$CODE" = "200" ] || fail "$ADMIN_URL returned HTTP $CODE"
ok "admin panel loads (HTTP 200)"

echo ""
if [[ -n "$ADMIN_PASS" ]]; then
  echo "ALL CHECKS PASSED — backend is healthy at $BASE"
else
  echo "PASSED (health and admin panel only) — $BASE"
fi
