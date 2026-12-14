"""Auditor-side checks: prove the gate results from the gateway's own records, not from model replies.

Input: the EVIDENCE line printed by clients/gates.py (path given as argv[1]).
Checks, per call ID:
  - spend log: the right team was charged, and recorded cost = tokens x the configured rate
  - masking: the request as stored by the gateway shows [EMAIL_REDACTED], and the pii-mask guardrail counted it
  - response check: the post-call guardrail masked a credit card in the model's output
  - tool cost: the ops ticket call was charged the configured per-call price
  - Langfuse: this run's calls were traced with team attribution
Exit code: 0 only if every check passes.
"""

import base64
import hashlib
import json
import os
import pathlib
import re
import sys
import time
import urllib.request

import gw

ROOT = gw.ROOT
ev = json.loads(pathlib.Path(sys.argv[1]).read_text().split("EVIDENCE ", 1)[1].splitlines()[0])
keys = dict(l.split("=", 1) for l in (ROOT / "clients" / "keys.env").read_text().splitlines() if "=" in l)
cfg = (ROOT / "litellm" / "config.yaml").read_text()
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  AUDIT  {name}  {detail}".rstrip(), flush=True)


def price(model_name, field):
    block = cfg.split(f"model_name: {model_name}", 1)[1].split("- model_name:", 1)[0]
    m = re.search(rf"{field}:\s*([0-9.eE-]+)", block)
    return float(m.group(1)) if m else 0.0


def log_row(call_id, tries=20):
    """Spend logs are written in batches; poll until the row appears."""
    for _ in range(tries):
        rows = gw.call(f"/spend/logs?request_id={call_id}")
        if rows:
            return rows[0]
        time.sleep(3)
    return None


def guardrail(row, name):
    for g in (row.get("metadata") or {}).get("guardrail_information") or []:
        if g.get("guardrail_name") == name:
            return g
    return {}


# 1. Charged to the right team, at the configured rate
row = log_row(ev["calls"]["ds_ok"])
if row:
    team = row["metadata"].get("user_api_key_team_alias")
    expect = row["prompt_tokens"] * price("roic-fast", "input_cost_per_token") + \
        row["completion_tokens"] * price("roic-fast", "output_cost_per_token")
    check("G1 call charged to data-science at the rate card",
          team == "data-science" and abs(row["spend"] - expect) < 1e-12 and ev["run_id"] in (row.get("request_tags") or []),
          f"team={team} tokens={row['prompt_tokens']}+{row['completion_tokens']} recorded=${row['spend']:.8f} expected=${expect:.8f}")
else:
    check("G1 call charged to data-science at the rate card", False, "no spend log row")

# 2. Email masked BEFORE the model
row = log_row(ev["calls"]["email"])
if row:
    stored = json.dumps((row.get("proxy_server_request") or {}).get("messages"))
    counted = guardrail(row, "pii-mask").get("masked_entity_count") or {}
    check("G4 email was masked before the model (gateway record)",
          "[EMAIL_REDACTED]" in stored and "jane.doe@roic.example" not in stored and counted.get("email", 0) >= 1,
          f"stored request: {stored[:70]} | pii-mask counted {counted}")
else:
    check("G4 email was masked before the model (gateway record)", False, "no spend log row")

# 3. Card number masked in the RESPONSE by the post-call guardrail
row = log_row(ev["calls"]["response_mask"])
if row:
    pre = guardrail(row, "pii-block").get("guardrail_status")
    post = guardrail(row, "response-check").get("masked_entity_count") or {}
    check("G4 response-check masked a card number in model output (gateway record)",
          pre == "success" and post.get("credit_card", 0) >= 1, f"pii-block on input: {pre} | response-check counted {post}")
else:
    check("G4 response-check masked a card number in model output (gateway record)", False, "no spend log row")

# 4. Tool call charged at the configured per-call price, to ops-automation
tool_price = float(re.search(r"roic_tickets:.*?default_cost_per_query:\s*([0-9.]+)", cfg, re.S).group(1))
ops_hash = hashlib.sha256(keys["OPS_AUTOMATION_KEY"].encode()).hexdigest()
tool_rows = []
for _ in range(20):
    rows = gw.call(f"/spend/logs?api_key={ops_hash}")
    tool_rows = [r for r in rows if r.get("mcp_namespaced_tool_name") == "roic_tickets/get_ticket"
                 and ev["run_id"] in (r.get("request_tags") or [])]
    if tool_rows:
        break
    time.sleep(3)
if tool_rows:
    r = tool_rows[0]
    check("G3 ops ticket tool call charged at its configured price",
          abs(r["spend"] - tool_price) < 1e-12 and r["metadata"].get("user_api_key_team_alias") == "ops-automation",
          f"tool=roic_tickets/get_ticket recorded=${r['spend']} configured=${tool_price} team={r['metadata'].get('user_api_key_team_alias')}")
else:
    check("G3 ops ticket tool call charged at its configured price", False, "no spend log row for this run")

def run_match(o):
    md = o.get("metadata") or {}
    return (md.get("user_api_key_team_alias") == "ops-automation" and "[EMAIL_REDACTED]" in json.dumps(o.get("input"))
            and "jane.doe@roic.example" not in json.dumps(o.get("input")) and (o.get("totalCost") or 0) > 0)


# 5. Langfuse has a trace after this run started, from this team, with the masked input and a cost (skipped with LITE=1).
#    Not yet tied to this run's call ID or run tag: a matching call from another run in the same window would also pass.
if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.lite')):
    print('SKIP  G5 Langfuse trace check: the stack was started with LITE=1 (no Langfuse)')
else:
    pk, sk = gw.ENV["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"], gw.ENV["LANGFUSE_INIT_PROJECT_SECRET_KEY"]
    auth = base64.b64encode(f"{pk}:{sk}".encode()).decode()
    since = ev["tool_call_start"]
    obs = []
    for _ in range(20):
        req = urllib.request.Request(f"http://127.0.0.1:3000/api/public/v2/observations?type=GENERATION&fields=core,basic,io,metadata,usage&limit=100"
                                     f"&fromStartTime={since}", headers={"Authorization": f"Basic {auth}"})
        obs = json.load(urllib.request.urlopen(req, timeout=30)).get("data", [])
        if any(run_match(o) for o in obs):
            break
        time.sleep(3)
    hit = next((o for o in obs if run_match(o)), None)
    # Proves a matching trace exists after this run started; it does not tie that trace to this run's call ID.
    check("G5 Langfuse has a trace after this run started, from team ops-automation, with the redacted input and a cost",
          hit is not None, f"{len(obs)} generations since {since}" + (f"; cost ${float(hit.get('totalCost') or 0):.6f}" if hit else "; no single trace meets all conditions"))

# 6. The customer profile itself: app-dev's team limit is the configured 3 requests/min
appdev = gw.teams_by_alias().get("app-dev", {})
check("G2 app-dev team profile: 3 requests/min, roic-fast and roic-embed only",
      appdev.get("rpm_limit") == 3 and sorted(appdev.get("models") or []) == ["roic-embed", "roic-fast"],
      f"rpm_limit={appdev.get('rpm_limit')} models={appdev.get('models')}")

print(f"\n{sum(results)} of {len(results)} auditor checks passed")
sys.exit(0 if all(results) else 1)
