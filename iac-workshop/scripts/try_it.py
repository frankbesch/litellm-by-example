#!/usr/bin/env python3
"""Your turn: the audience picks a team, a model and a prompt; the gateway decides, live.

  TEAM=app-dev MODEL=roic-reasoning PROMPT="hi" python3 scripts/try_it.py
  make step-2d TEAM=ops-automation MODEL=roic-embed           (workshop beat 2d)
  make step-4d PROMPT="Email jane.doe@roic.example the fix"   (workshop beat 4d)

Prints one GATEWAY line (SERVED, BLOCKED, REFUSED or RATE-LIMITED), the gateway's own reason, and for a
served call the gateway's record: who was charged, what it cost, what the model actually received.
The model's reply is printed last and labeled: it is never the proof.
"""

import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
GW = os.environ.get("GW", "http://127.0.0.1:4000")
TEAMS = {"data-science": "DATA_SCIENCE_KEY", "ops-automation": "OPS_AUTOMATION_KEY", "app-dev": "APP_DEV_KEY"}
MODELS = ["roic-fast", "roic-reasoning", "roic-fast-openai", "roic-embed", "gpt-4o"]


def fail(msg):
    print(f"input refused: {msg}")
    sys.exit(2)


team = os.environ.get("TEAM", "ops-automation")
model = os.environ.get("MODEL", "roic-fast")
prompt = os.environ.get("PROMPT", "Say hello in five words.")
if team not in TEAMS:
    fail(f"TEAM must be one of {', '.join(TEAMS)}")
if model not in MODELS:
    fail(f"MODEL must be one of {', '.join(MODELS)}")
if not prompt.strip() or len(prompt) > 500:
    fail("PROMPT must be 1 to 500 characters")
keys = dict(l.split("=", 1) for l in (ROOT / "clients" / "keys.env").read_text().splitlines() if "=" in l)

print(f"you sent    team {team} · model {model} · prompt {json.dumps(prompt)[:120]}")
body = {"model": model, "max_tokens": 40, "messages": [{"role": "user", "content": prompt}]}
req = urllib.request.Request(GW + "/v1/chat/completions", data=json.dumps(body).encode(),
                             headers={"Authorization": f"Bearer {keys[TEAMS[team]]}", "Content-Type": "application/json"})
t0 = time.time()
try:
    with urllib.request.urlopen(req, timeout=90) as r:
        code, hdrs, data = r.status, r.headers, json.load(r)
except urllib.error.HTTPError as e:
    code, hdrs = e.code, e.headers
    try:
        data = json.loads(e.read())
    except ValueError:
        data = {}
except (urllib.error.URLError, TimeoutError) as e:
    print(f"no answer from the gateway: {e}")
    sys.exit(1)

if code != 200:
    reason = str((data.get("error") or {}).get("message") or data)[:220]
    verdict = ("BLOCKED" if "Content blocked" in reason or "guardrail" in reason.lower()
               else "RATE-LIMITED" if code == 429 else "REFUSED")
    print(f"GATEWAY {verdict} HTTP {code}: {reason}")
    print("over this team's requests-per-minute limit." if verdict == "RATE-LIMITED"
          else "this refusal came from the gateway, not from a model." if verdict == "BLOCKED" or code in (401, 403)
          else "the gateway returned this error; the reason says whether the model server raised it.")
    sys.exit(0)

cid = hdrs.get("x-litellm-call-id", "")
print(f"GATEWAY SERVED HTTP 200 by {data.get('model', model)} in {time.time() - t0:.1f} s")
sys.path.insert(0, str(ROOT / "scripts"))
import gw  # noqa: E402  (master key, host side; needed only to read the spend log)

row = None
for _ in range(10):
    rows = gw.call(f"/spend/logs?request_id={cid}") if cid else []
    if rows:
        row = rows[0]
        break
    time.sleep(3)
if row:
    md = row.get("metadata") or {}
    print(f"charged to  team {md.get('user_api_key_team_alias')} · cost ${row.get('spend', 0):.8f} · "
          f"{row.get('prompt_tokens')} in, {row.get('completion_tokens')} out")
    msgs = (row.get("proxy_server_request") or {}).get("messages") or []
    saw = msgs[-1].get("content") if msgs else None
    print(f"model saw   {json.dumps(saw)[:200]}" + ("   <- masked by the gateway" if saw != prompt else ""))
else:
    print("charged to  (spend-log row not written yet; rerun scripts/lookup.py " + cid + ")")
reply = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "(no text)"
print(f"model reply {json.dumps(reply)[:160]}   (model text, not proof)")
