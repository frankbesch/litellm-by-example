#!/bin/bash
# "Workshop ready" means more than "containers started": the gateway and Langfuse answer health checks,
# a local model answers one request, and the gateway can list the internal tools. Exit 1 if not ready in time.
cd "$(dirname "$0")/.."
MK=$(sed -n 's/^LITELLM_MASTER_KEY=//p' .env)
a=000; b=000
for i in $(seq 1 40); do
  a=$(curl -s -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:4000/health/readiness)
  if [ -f .lite ]; then b=200; else   # LITE=1: Langfuse is not started
    b=$(curl -s -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:3000/api/public/health); fi
  [ "$a" = 200 ] && [ "$b" = 200 ] && break
  sleep 6
done
echo "gateway readiness=$a langfuse health=$( [ -f .lite ] && echo "skipped (LITE=1)" || echo $b )"
[ "$a" = 200 ] && [ "$b" = 200 ] || { echo "NOT READY: services did not become healthy"; exit 1; }

c=$(curl -s -m 180 -o /dev/null -w '%{http_code}' http://127.0.0.1:4000/v1/chat/completions \
  -H "Authorization: Bearer $MK" -H 'Content-Type: application/json' \
  -d '{"model":"roic-fast","max_tokens":1,"messages":[{"role":"user","content":"hi"}]}')
echo "local model answers: HTTP $c"
[ "$c" = 200 ] || { echo "NOT READY: model call failed"; exit 1; }

n=$(curl -s -m 30 http://127.0.0.1:4000/v1/mcp/server -H "Authorization: Bearer $MK" \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d if isinstance(d,list) else d.get('data',[])))" 2>/dev/null)
echo "MCP servers registered: ${n:-0}"
[ "${n:-0}" -ge 3 ] || { echo "NOT READY: expected 3 MCP servers"; exit 1; }
python3 scripts/mcp_smoke.py || { echo "NOT READY: tool call through the gateway failed"; exit 1; }
echo "READY"
