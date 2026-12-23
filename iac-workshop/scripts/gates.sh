#!/bin/bash
# Run the gates. Exit code is nonzero if ANY check fails.
#   1. fresh demo keys for this run (scripts/run_keys.py)
#   2. team-side checks from the 'team laptop' container (clients/gates.py)
#   3. auditor checks against the gateway's own records and Langfuse (scripts/verify.py)
# Log: results/<date>/gates-<HHMMSS>.log
set -uo pipefail
cd "$(dirname "$0")/.."
run_id="run-$(date +%Y%m%d-%H%M%S)"
out="results/$(date +%F)"; mkdir -p "$out"
f="$out/gates-$(date +%H%M%S).log"
[ -n "${ROIC_PROJECT:-}" ] || ROIC_PROJECT=$(sed -n 's/^ROIC_PROJECT ?= *//p' project.env)   # compose project name (project.env)

python3 scripts/run_keys.py "$run_id" | tee "$f" || { echo "FAIL  setup  could not create run keys" | tee -a "$f"; exit 1; }

# Internal IPs of the model and tool servers, so G1 can prove isolation by IP as well as by name.
ip() { docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}' "$1" 2>/dev/null | awk '{print $1}'; }
docker exec -w /work -e OLLAMA_IP="$(ip "$ROIC_PROJECT-ollama-1")" -e MCP_TICKETS_IP="$(ip "$ROIC_PROJECT-mcp-tickets-1")" \
  "$ROIC_PROJECT-client-1" python gates.py 2>&1 | grep -v -i warning | tee -a "$f"
team_rc=${PIPESTATUS[0]}

python3 scripts/verify.py "$f" 2>&1 | tee -a "$f"
audit_rc=${PIPESTATUS[0]}

if [ "$team_rc" -eq 0 ] && [ "$audit_rc" -eq 0 ]; then
  echo "ALL CHECKS PASSED ($run_id)" | tee -a "$f"; rc=0
else
  echo "CHECKS FAILED ($run_id): team-side exit $team_rc, auditor exit $audit_rc" | tee -a "$f"; rc=1
fi
echo "saved $f"
exit $rc
