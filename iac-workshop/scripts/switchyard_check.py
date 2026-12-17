#!/usr/bin/env python3
"""Does a model router keep the team rules? (make switchyard)

Starts a second gateway next to the lab's own, at 127.0.0.1:4500: same config, same database, plus one more model name.
`roic-auto` is NVIDIA Switchyard inside LiteLLM. It sends a call to roic-fast, or to roic-reasoning when the agent is stuck.
Then it makes throwaway keys in two teams and checks the routed calls: route, price, filters, rights, rate limit, budget.
At the end it deletes the keys and the container; the spend records of the calls stay. Needs make up and make seed, and the internet once. Prints no key.
"""
import hashlib
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROJECT = os.environ.get("ROIC_PROJECT") or next(
    l.split("=", 1)[1].strip() for l in (ROOT / "project.env").read_text().splitlines() if l.startswith("ROIC_PROJECT "))
MARK = f"sy-{uuid.uuid4().hex[:8]}"
GW, IMAGE, BOX, CONFIG = "http://127.0.0.1:4500", "roic-switchyard:local", f"{PROJECT}-{MARK}", ROOT / f"switchyard/config.generated-{MARK}.yaml"
FAST, STRONG = "ollama_chat/granite3.3:2b", "ollama_chat/qwen3:4b-instruct"
ROUTER = """  - model_name: roic-auto
    litellm_params:
      model: auto_router/switchyard
      switchyard_router_config:
        algorithm: stage_router
        models: {capable: roic-reasoning, efficient: roic-fast}
        options: {picker: efficient_first, confidence_threshold: 0.5, recent_window: 3}

"""
results, keys = [], []


def sh(*argv, check=True):
    p = subprocess.run(argv, capture_output=True, text=True)
    if check and p.returncode:
        raise SystemExit(f"{' '.join(argv[:3])} failed: {(p.stderr or p.stdout).strip()[-600:]}")
    return p.stdout.strip()


def call(key, path, body=None):
    req = urllib.request.Request(GW + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, json.load(r), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400], {}


def check(name, ok, detail):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}", flush=True)


def ask(key, text, model="roic-auto", stuck=False):
    msgs = [{"role": "system", "content": "You are a coding agent. Answer in one short sentence."}, {"role": "user", "content": f"{MARK} {text}"}]
    if stuck:   # the same test fails three times in a row
        for i in range(3):
            msgs += [{"role": "assistant", "content": None, "tool_calls": [{"id": f"c{i}", "type": "function", "function":
                      {"name": "Bash", "arguments": json.dumps({"command": "pytest tests/test_dates.py -q"})}}]},
                     {"role": "tool", "tool_call_id": f"c{i}", "content": "Traceback (most recent call last):\nAssertionError\nexit code 1"}]
        msgs.append({"role": "user", "content": "Continue."})
    return call(key, "/v1/chat/completions", {"model": model, "max_tokens": 20, "messages": msgs})


def main():
    env = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
    saved = dict(l.split("=", 1) for l in (ROOT / "clients/keys.env").read_text().splitlines() if "=" in l)
    team, APP = saved["DATA_SCIENCE_TEAM_ID"].strip(), saved["APP_DEV_TEAM_ID"].strip()
    master, config = env["LITELLM_MASTER_KEY"].strip(), (ROOT / "litellm/config.yaml").read_text()
    marker = "# R3: internal tools"
    if config.count(marker) != 1:
        raise SystemExit(f"litellm/config.yaml has no single line '{marker}', so the router entry has no place")
    CONFIG.write_text(config.replace(marker, ROUTER + marker))
    sh("docker", "build", "-q", "-t", IMAGE, str(ROOT / "switchyard"))
    # The lab gateway's own settings, passed by name: no value appears in a command line.
    names = ["LITELLM_MASTER_KEY", "LITELLM_SALT_KEY", "DATABASE_URL", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST",
             "LITELLM_TELEMETRY", "MODEL_ENDPOINT_TOKEN"]
    for pair in json.loads(sh("docker", "inspect", "--format", "{{json .Config.Env}}", f"{PROJECT}-litellm-1")):
        k, v = pair.split("=", 1)
        if k in names:
            os.environ[k] = v
    sh("docker", "run", "-d", "--name", BOX, "--network", f"{PROJECT}_default", "-p", "127.0.0.1:4500:4000", *[x for n in names for x in ("-e", n)],
       "-v", f"{CONFIG}:/app/config.yaml:ro", IMAGE, "--config", "/app/config.yaml", "--port", "4000")
    for net in ("models", "tools"):
        sh("docker", "network", "connect", f"{PROJECT}_{net}", BOX)
    for _ in range(90):
        try:
            if call(master, "/health/readiness")[0] == 200:
                break
        except OSError:
            pass
        time.sleep(2)
    else:
        raise SystemExit("the second gateway did not get ready:\n" + sh("docker", "logs", "--tail", "15", BOX, check=False))
    version = sh("docker", "exec", BOX, "/app/.venv/bin/python", "-c",
                 "from importlib.metadata import version as v; print('LiteLLM', v('litellm'), '· nemo-switchyard', v('nemo-switchyard'))")
    print(f"{version} · run {MARK}")

    # The two teams are not changed, except for one added model name, taken away again at the end.
    def models_of(t):
        return call(master, f"/team/info?team_id={t}")[1]["team_info"]["models"]

    before = {t: models_of(t) for t in (team, APP)}
    if any("roic-auto" in m for m in before.values()):
        raise SystemExit("a team already has roic-auto (a run that was cut off?). Run make seed to put the teams back, then try again.")

    def key(team=team, **kw):
        code, body, _ = call(master, "/key/generate", {"team_id": team, "key_alias": f"{MARK}-{len(keys)}", "duration": "30m", **kw})
        if code != 200:
            raise SystemExit(f"could not make a key: HTTP {code} {body}")
        keys.append(body["key"])
        return body["key"]

    try:
        for t, models in before.items():
            if call(master, "/team/update", {"team_id": t, "models": [*models, "roic-auto"]})[0] != 200:
                raise SystemExit("could not give a team roic-auto, so this run shows nothing")
        routed = key(models=["roic-auto", "roic-fast", "roic-reasoning"])
        c1, r1, h1 = ask(routed, "say ok")
        c2, r2, h2 = ask(routed, "fix the test", stuck=True)
        check("first turn goes to the cheap model", h1.get("x-litellm-model-name") == FAST, f"HTTP {c1}, {h1.get('x-litellm-model-name')}")
        check("a stuck agent goes to the strong model", h2.get("x-litellm-model-name") == STRONG, f"HTTP {c2}, {h2.get('x-litellm-model-name')}")

        c, body, _ = ask(routed, "my SSN is 123-45-6789")
        check("an SSN in a routed prompt is blocked", c == 400 and "us_ssn" in str(body), f"HTTP {c}")
        c3, r3, _ = ask(routed, "write to jane.doe@roic.example")

        c, body, _ = ask(key(models=["roic-fast"]), "say ok")
        check("a key without roic-auto is refused", c == 403 and "roic-auto" in str(body), f"HTTP {c}")
        # A known gap, shown and not scored: the gateway checks the name that was asked for, not the model the router picks.
        narrow = key(team=APP, models=["roic-auto", "roic-fast"])
        direct = ask(narrow, "say ok", model="roic-reasoning")[0]
        c, body, h = ask(narrow, "fix the test", stuck=True)
        gap = direct == 403 and c == 200 and h.get("x-litellm-model-name") == STRONG
        if direct != 403 or c not in (200, 403):
            check("app-dev and the strong model", False, f"unexpected: asked directly HTTP {direct}, through roic-auto HTTP {c}")
        print(f"{'NOTE' if gap else 'CHANGED'}  app-dev may not use roic-reasoning: asked directly HTTP {direct}; through roic-auto HTTP {c}, "
              f"{h.get('x-litellm-model-name', 'no model')}" + ("  -> give roic-auto only to a team that may use both models" if gap else
              "  -> this used to get through; check the note in LAB-GUIDE.md"), flush=True)

        limited = key(models=["roic-auto", "roic-fast", "roic-reasoning"], rpm_limit=2)
        if time.time() % 60 > 30:
            time.sleep(61 - time.time() % 60)       # start early in a minute, so the count does not restart half way
        codes = [ask(limited, "say ok")[0] for _ in range(4)]
        check("a key's rate limit holds (2 a minute)", codes == [200, 200, 429, 429], f"HTTP {codes}")

        poor = key(models=["roic-auto", "roic-fast", "roic-reasoning"], max_budget=0.000001)
        codes = []
        for _ in range(8):
            code, body, _ = ask(poor, "say ok")
            codes.append(code)
            if code != 200:
                break
            time.sleep(5)
        check("a key's budget holds", codes[0] == 200 and codes[-1] == 422 and "Budget has been exceeded" in str(body), f"HTTP {codes}")

        # Each of the three answered calls is found again by its own id.
        sent = {r["id"]: h.get("x-litellm-model-name") for r, h in ((r1, h1), (r2, h2))} if c1 == c2 == 200 else {}
        mail = r3["id"] if c3 == 200 else None
        rows = {}
        for _ in range(15):     # spend rows are written in batches
            got = call(master, f"/spend/logs?api_key={hashlib.sha256(routed.encode()).hexdigest()}")[1]
            rows = {r["request_id"]: r for r in got if isinstance(r, dict)}
            if mail in rows and all(i in rows for i in sent):
                break
            time.sleep(4)
        good, shown = len(sent) == 2 and all(i in rows for i in sent), []
        for i, answered in sent.items():
            r = rows.get(i, {})
            block = config.split(f"model: {answered}\n", 1)[-1]        # this model's prices in litellm/config.yaml
            p_in, p_out = (float(re.search(rf"{n}_cost_per_token: ([0-9.]+)", block).group(1)) for n in ("input", "output"))
            due = r.get("prompt_tokens", 0) * p_in + r.get("completion_tokens", 0) * p_out
            good = good and r.get("model") == answered and due > 0 and abs(r["spend"] - due) < 1e-9 and r.get("team_id") == team
            shown.append(f"{answered} ${r.get('spend', 0):.7f}")
        check("both routed calls are charged to the team at the price of the model that answered", good, "; ".join(shown) or "no rows")
        stored = json.dumps((rows.get(mail) or {}).get("proxy_server_request") or "")
        check("an email in a routed prompt is masked before the model", MARK in stored and "jane.doe@" not in stored and "EMAIL_REDACTED" in stored,
              "read in the stored prompt")
    finally:
        # Every cleanup step is tried, whatever happened to the one before it.
        def tidy(what, path, body):
            try:
                code = call(master, path, body)[0]
            except Exception as e:      # whatever went wrong, the next step still runs
                code = type(e).__name__
            if code != 200:
                check(f"cleanup: {what}", False, f"{code}. Run make seed to put the teams back.")
        if keys:
            tidy("delete the throwaway keys", "/key/delete", {"keys": keys})
        for t, models in before.items():
            tidy("take roic-auto away from a team", "/team/update", {"team_id": t, "models": models})
    check("both teams have their own model list back", all(sorted(models_of(t)) == sorted(m) for t, m in before.items()), "compared with the start")


signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))     # so that a stopped run still cleans up
try:
    main()
finally:
    gone = sh("docker", "rm", "-f", BOX, check=False)      # this run's own container: the name carries the run id
    CONFIG.unlink(missing_ok=True)
if gone != BOX:
    check("cleanup: remove the second gateway", False, f"run docker rm -f {BOX}")
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
