#!/usr/bin/env bash
# Lab reset for the Admin UI walkthrough. Run it before a fresh pass through WALKTHROUGH.md.
# It removes only what the walkthrough creates, so the next run's adds are real:
#   - virtual keys whose alias starts with "finance-pilot-key"
#   - the team "finance-pilot"
#   - the UI-added model "roic-fast-ui" (database models only; the four config models are never touched)
# Seeded teams (app-dev, data-science, ops-automation), MCP servers, other UI models and spend logs are never touched.
# Default is a DRY RUN that only lists what it would delete. Add --yes to delete. It prints the state before and after.
# The master key is read from the lab's .env and is never printed.
set -euo pipefail
ENV_FILE="${LAB_ENV:-$(cd "$(dirname "$0")/../iac-workshop" && pwd)/.env}"
BASE="${LAB_URL:-http://127.0.0.1:4000}"
[ -f "$ENV_FILE" ] || { echo "No lab .env at $ENV_FILE (set LAB_ENV)"; exit 2; }
curl -s -m 5 "$BASE/health/liveliness" >/dev/null || { echo "Lab not answering at $BASE. Start it: cd ../iac-workshop && make up"; exit 2; }
ENV_FILE="$ENV_FILE" BASE="$BASE" APPLY="${1:-}" python3 - <<'PY'
import json, os, sys, urllib.request
env = {}
for line in open(os.environ['ENV_FILE']):
    line = line.strip()
    if line and not line.startswith('#') and '=' in line:
        k, v = line.split('=', 1); env[k.strip()] = v.strip().strip('"').strip("'")
KEY = env.get('LITELLM_MASTER_KEY')
if not KEY: sys.exit('LITELLM_MASTER_KEY missing in the lab .env')
BASE, APPLY = os.environ['BASE'], os.environ['APPLY'] == '--yes'
def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Authorization': f'Bearer {KEY}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=20) as r: return json.loads(r.read() or b'{}')
def state():
    keys = call('GET', '/key/list?return_full_object=true&size=100').get('keys', [])
    keys = [k for k in keys if isinstance(k, dict) and (k.get('key_alias') or '').startswith('finance-pilot-key')]
    teams = call('GET', '/team/list')
    teams = teams if isinstance(teams, list) else teams.get('teams', [])
    teams = [t for t in teams if t.get('team_alias') == 'finance-pilot']
    models = [m for m in call('GET', '/model/info').get('data', [])
              if m.get('model_name') == 'roic-fast-ui' and (m.get('model_info') or {}).get('db_model')]
    return keys, teams, models
def show(tag, s):
    k, t, m = s
    print(f"{tag}: keys {[x.get('key_alias') for x in k]} · teams {[x.get('team_alias') for x in t]} · models {[x['model_name'] for x in m]}")
s = state(); show('BEFORE', s)
k, t, m = s
if not (k or t or m): print('Clean: nothing to delete.'); sys.exit(0)
if not APPLY: print('DRY RUN. Nothing deleted. Run again with --yes to delete the items above.'); sys.exit(0)
if k: call('POST', '/key/delete', {'keys': [x['token'] for x in k]})
if t: call('POST', '/team/delete', {'team_ids': [x['team_id'] for x in t]})
for x in m: call('POST', '/model/delete', {'id': x['model_info']['id']})
after = state(); show('AFTER ', after)
print('Clean.' if not any(after) else 'NOT CLEAN: see AFTER line.'); sys.exit(0 if not any(after) else 1)
PY
