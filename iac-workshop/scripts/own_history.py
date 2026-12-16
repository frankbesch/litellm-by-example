#!/usr/bin/env python3
"""Who can read a team's stored prompts? Two people share one team key; a third holds another team's key.

  python3 scripts/own_history.py

1. Alice sends a prompt with an email address in it, then one with a made-up SSN that the gateway blocks.
2. Bob, on the same key, asks the gateway for the key's history.
3. The other team's key asks for the same history.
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


def ask(text):
    return call(SHARED, "/v1/chat/completions", {"model": "roic-fast", "max_tokens": 5, "messages": [{"role": "user", "content": f"{MARK} {text}"}]}, "alice@roic.example")[0]


print(f"alice, shared key   email prompt: HTTP {ask(f'Say ok to {EMAIL}')}   SSN prompt: HTTP {ask(f'My SSN is {SSN}')}")
mine = []
for _ in range(12):                                    # spend rows are written in batches
    code, rows = call(SHARED, "/spend/logs", person="bob@roic.example")
    if code != 200:
        sys.exit(f"bob, shared key     HTTP {code}: this gateway does not let a team key read its history (older than 1.112?)")
    mine = [r for r in rows if MARK in json.dumps(r)]
    if len(mine) >= 2:
        break
    time.sleep(5)
if not mine:
    sys.exit("alice's rows did not arrive within a minute, so this run shows nothing. Try again.")
text = json.dumps(mine)
print(f"bob, shared key     reads {len(mine)} of alice's 2 rows · email readable: {'YES' if EMAIL in text else 'no, masked'} · "
      f"SSN readable: {'YES' if SSN in text else 'no' if len(mine) >= 2 else 'not known, the blocked call has no row yet'}")
code, rows = call(OTHER, "/spend/logs")
seen = sum(MARK in json.dumps(r) for r in rows or [])
code2, _ = call(OTHER, f"/spend/logs?api_key={hashlib.sha256(SHARED.encode()).hexdigest()}")
print(f"the other team      own history: HTTP {code}, {seen} of alice's rows · asking for the shared key's rows: HTTP {code2}")
sys.exit(0 if not seen and code2 == 403 else "FAIL: another team could read these rows")
