#!/usr/bin/env python3
"""Seed real team traffic in the lab, so the Admin UI has something to show.

Sends real chat calls through the gateway with each seeded team's own key (iac-workshop/clients/keys.env, written by
`make seed`), so the Teams list and Usage show activity per team. Nothing is faked: every number comes from
calls the local models actually answered, priced at the lab's assumed rates. Also puts ops-automation's budget back
to its seeded $2, in case an earlier budget test lowered it. Keys are read from the file and never printed.
Run from this folder after `make up` and `make seed` in ../iac-workshop: python3 seed-traffic.py [--dry]
"""
import json, os, pathlib, random, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

LAB = pathlib.Path(os.environ.get("LAB_DIR", pathlib.Path(__file__).resolve().parent.parent / "iac-workshop"))
BASE = "http://127.0.0.1:4000"
env = dict(l.split("=", 1) for l in (LAB / "clients/keys.env").read_text().split() if "=" in l)
lab = {k: v.strip().strip("'\"") for k, v in (l.split("=", 1) for l in (LAB / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))}
MASTER = lab["LITELLM_MASTER_KEY"]

PROMPTS = {
    "data-science": ["Summarize the trade-offs of gradient boosting versus random forests for churn prediction, in about 200 words.",
                     "Explain how to detect data drift in a weekly sales forecasting model. Give five concrete checks.",
                     "Write a short plan for an A/B test of a new pricing page, including sample size reasoning."],
    "ops-automation": ["Draft a runbook step list for restarting a stuck message queue consumer, with checks after each step.",
                       "Explain the difference between liveness and readiness probes, with one example of each.",
                       "Write an incident summary template for a 30-minute API outage, with the fields an on-call engineer fills in."],
    "app-dev": ["Explain how to add retry with exponential backoff to an HTTP client, in about 150 words.",
                "Write a short code review checklist for a REST endpoint that accepts file uploads."],
}
PLAN = {"data-science": (["roic-fast", "roic-fast", "roic-reasoning"], 8), "ops-automation": (["roic-fast", "roic-reasoning"], 6), "app-dev": (["roic-fast"], 4)}   # sequential: one local GPU queue
KEYVAR = {"data-science": "DATA_SCIENCE_KEY", "ops-automation": "OPS_AUTOMATION_KEY", "app-dev": "APP_DEV_KEY"}


def call(path, body, key, timeout=240):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:              # timeout or reset: count it, keep going
        return 0, {}


def team_calls(team):
    models, n = PLAN[team]
    key = env[KEYVAR[team]].strip().strip("'\"")
    ok = bad = 0
    for i in range(n):
        st, _ = call("/chat/completions", {"model": models[i % len(models)], "max_tokens": 150,
                                           "messages": [{"role": "user", "content": random.choice(PROMPTS[team])}]}, key)
        ok, bad = (ok + 1, bad) if st == 200 else (ok, bad + 1)
        if team == "app-dev":
            time.sleep(21)          # app-dev is seeded at 3 requests per minute
    return team, ok, bad


if __name__ == "__main__":
    tid = env["OPS_AUTOMATION_TEAM_ID"].strip().strip("'\"")
    if "--dry" in sys.argv:
        print("dry: would reset ops-automation max_budget to 2.0 and send", {t: PLAN[t][1] for t in PLAN}); sys.exit(0)
    st, _ = call("/team/update", {"team_id": tid, "max_budget": 2.0}, MASTER)
    print("ops-automation budget back to $2.00:", st)
    for t in PLAN:
        team, ok, bad = team_calls(t)
        print(f"{team}: {ok} answered, {bad} refused or failed", flush=True)
