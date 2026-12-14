"""Auditor view of one call: who was charged, what it cost, what the model received, which guardrails acted.

Usage: python3 scripts/lookup.py <x-litellm-call-id>
Take the call ID from the response header `x-litellm-call-id` (curl -D - shows headers).
Spend logs are written in batches, so wait ~10 seconds after the call.
"""

import json
import sys
import time

import gw

if len(sys.argv) != 2:
    sys.exit(__doc__)
rows = []
for _ in range(10):
    rows = gw.call(f"/spend/logs?request_id={sys.argv[1]}")
    if rows:
        break
    time.sleep(3)
if not rows:
    sys.exit("No spend-log row yet for that call ID. Wait a few seconds and retry.")
r = rows[0]
md = r.get("metadata") or {}
cb = md.get("cost_breakdown") or {}
print(f"team        {md.get('user_api_key_team_alias')}   key {md.get('user_api_key_alias')}")
print(f"end user    {r.get('end_user') or '(none: API key only)'}")
print(f"model       {r.get('model_group') or r.get('model')}  (served by {r.get('api_base')})")
print(f"tokens      {r.get('prompt_tokens')} in, {r.get('completion_tokens')} out")
print(f"cost        ${r.get('spend'):.8f}  (input ${cb.get('input_cost', 0) or 0:.8f}, output ${cb.get('output_cost', 0) or 0:.8f})")
msgs = (r.get("proxy_server_request") or {}).get("messages")
print(f"model saw   {json.dumps(msgs)[:300]}")
for g in md.get("guardrail_information") or []:
    masked = g.get("masked_entity_count") or {}
    print(f"guardrail   {g.get('guardrail_name'):<18}{g.get('guardrail_mode'):<14}{g.get('guardrail_status'):<10}"
          f"{'masked ' + json.dumps(masked) if masked else ''}")
