#!/usr/bin/env python3
"""Who can read a team's stored prompts? Two people share one team key; a third holds another team's key.

  python3 scripts/own_history.py

1. Alice sends a prompt with an email address in it, then one with a made-up SSN that the gateway blocks.
2. Bob, on the same key, asks the gateway for the key's history.
3. The other team's key asks for the same history.
4. Carol gets a key of her own in the same team, and asks too. Her key is deleted at the end.
Prints what each of them got back, never a key. The two prompts are synthetic. Needs LiteLLM 1.112 or newer and make up, make seed.
"""
import hashlib
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
GW = "http://127.0.0.1:4000"
keys = dict(l.split("=", 1) for l in (ROOT / "clients/keys.env").read_text().splitlines() if "=" in l)
SHARED, OTHER = keys["DATA_SCIENCE_KEY"].strip(), keys["OPS_AUTOMATION_KEY"].strip()
MARK, EMAIL, SSN = f"history-{uuid.uuid4().hex[:8]}", "jane.doe@roic.example", "123-45-6789"


def call(key, path, body=None, person=None):
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if person:
        headers["X-OpenWebUI-User-Email"] = person
    req = urllib.request.Request(GW + path, data=json.dumps(body).encode() if body else None, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, None


def status(key, path):
    """HTTP status, how many of alice's rows came back."""
    code, rows = call(key, path)
    return code, sum(MARK in json.dumps(r) for r in rows) if isinstance(rows, list) else 0


def ask(text):
    return call(SHARED, "/v1/chat/completions", {"model": "roic-fast", "max_tokens": 5, "messages": [{"role": "user", "content": f"{MARK} {text}"}]}, "alice@roic.example")[0]


sent = ask(f"Say ok to {EMAIL}"), ask(f"My SSN is {SSN}")
print(f"alice, shared key   email prompt: HTTP {sent[0]}   SSN prompt: HTTP {sent[1]}")
if sent != (200, 400):
    sys.exit("FAIL: expected 200 and 400, so this run shows nothing about the history")
mine = []
for _ in range(12):                                    # spend rows are written in batches
    code, rows = call(SHARED, "/spend/logs", person="bob@roic.example")
    if code != 200:
        sys.exit(f"bob, shared key     HTTP {code}: this gateway does not let a team key read its history (older than 1.112?)")
    mine = [r for r in rows if MARK in json.dumps(r)]
    if len(mine) >= 2:
        break
    time.sleep(5)
if len(mine) < 2:
    sys.exit("alice's two rows did not arrive within a minute, so this run shows nothing. Try again.")
prompts = [json.dumps((r.get("proxy_server_request") or {}).get("messages") or r.get("messages") or "") for r in mine]
replies = [((r.get("response") or {}).get("choices") or [{}])[0].get("message", {}).get("content") for r in mine if isinstance(r.get("response"), dict)]
if not any("EMAIL_REDACTED" in p or EMAIL in p for p in prompts):
    sys.exit("FAIL: the stored email prompt was not found, so this run shows nothing")
email, ssn, reply = any(EMAIL in p for p in prompts), any(SSN in p for p in prompts), any(replies)
print(f"bob, shared key     reads {len(mine)} of alice's 2 rows · email readable: {'YES' if email else 'no, masked'} · "
      f"SSN readable: {'YES' if ssn else 'no'} · the model's reply readable: {'YES' if reply else 'no'}")
shared_rows = f"/spend/logs?api_key={hashlib.sha256(SHARED.encode()).hexdigest()}"
(c1, n1), (c2, n2) = status(OTHER, "/spend/logs"), status(OTHER, shared_rows)
print(f"the other team      own history: HTTP {c1}, {n1} of alice's rows · asking for the shared key's rows: HTTP {c2}")

env = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
MASTER = env["LITELLM_MASTER_KEY"].strip()
code, made = call(MASTER, "/key/generate", {"team_id": keys["DATA_SCIENCE_TEAM_ID"].strip(), "models": ["roic-fast"], "duration": "10m",
                                            "key_alias": f"{MARK}-carol"})
if code != 200:
    sys.exit(f"FAIL: could not make carol's key: HTTP {code}")
try:
    (c3, n3), (c4, n4) = status(made["key"], "/spend/logs"), status(made["key"], shared_rows)
finally:
    gone = call(MASTER, "/key/delete", {"keys": [made["key"]]})[0]
print(f"carol, her own key  own history: HTTP {c3}, {n3} of alice's rows · asking for the shared key's rows: HTTP {c4} · her key deleted: HTTP {gone}")
ok = not email and c1 == c3 == 200 and c2 == c4 == 403 and not (n1 or n2 or n3 or n4) and gone == 200
print("as the guide says" if ok and ssn and reply else "DIFFERENT from the guide: read the lines above")
sys.exit(0 if ok and ssn and reply else 1)
