#!/usr/bin/env python3
"""make doctor: after setup, say what is wrong and the one command that fixes it. It does not change the lab's setup;
it sends one small test request through the gateway and saves a report.

Checks, in order: Docker engine and its size, Docker's own disk, each container of the current mode (full, or
light after `make up LITE=1`), gateway readiness and its database, Langfuse (full mode), the three models, the
team keys, one model call, and the MCP tool servers. Prints one OK / WARN / FIX line per check, then a verdict
and the first command to run. Saves the same report, plus the last log lines of any unhealthy container, to
results/doctor/doctor-<UTC time>.txt with keys and secrets masked, so it can be sent to whoever helps you.
Exit 0 when nothing needs fixing, 1 otherwise. Python standard library only.
"""
import datetime
import json
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
GW = "http://127.0.0.1:4000"
PROJECT = __import__("os").environ.get("ROIC_PROJECT") or next(   # compose project name, set once in project.env
    l.split("=", 1)[1].strip() for l in (ROOT / "project.env").read_text().splitlines() if l.startswith("ROIC_PROJECT "))
LITE = (ROOT / ".lite").exists()
LITE_SERVICES = ["litellm", "litellm-db", "ollama", "mcp-docs", "mcp-tickets", "mcp-status", "client"]
OLLAMA_IMAGE = re.search(r"image: (ollama/ollama:\S+)", (ROOT / "compose.yaml").read_text()).group(1)
LANGFUSE_SERVICES = ["langfuse-web", "langfuse-worker", "clickhouse", "minio", "redis", "postgres"]
MODELS = ["qwen3:4b-instruct", "granite3.3:2b", "nomic-embed-text"]
UP = "make up" + (" LITE=1" if (pathlib.Path(__file__).resolve().parent.parent / ".lite").exists() else "")
RETRY = "make down, then " + UP + " (keeps your data)"

lines, fixes, details = [], [], []


def mask(text):
    text = re.sub(r"sk-[A-Za-z0-9_\-]{4,}", "sk-****", text)
    return re.sub(r"(?i)(password|secret|salt|master_key|api_key|token)([\"'=: ]+)[^\s\"',]+", r"\1\2****", text)


def report(level, what, fix=None):
    lines.append(f"{level:<5} {what}" + (f"  ->  {fix}" if fix and level != "OK" else ""))
    if level == "FIX" and fix:
        fixes.append(fix)


def sh(args, timeout=30):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def http(method, path, key=None, body=None, timeout=20):
    req = urllib.request.Request(GW + path if path.startswith("/") else path, method=method,
                                 data=json.dumps(body).encode() if body else None)
    if key:
        req.add_header("Authorization", "Bearer " + key)
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except (urllib.error.URLError, OSError) as e:
        return 0, str(e)


def env_file(path):
    p = ROOT / path
    if not p.is_file():
        return {}
    return dict(l.split("=", 1) for l in p.read_text().splitlines() if "=" in l and not l.startswith("#"))


def main():
    # 1. Docker engine
    rc, out = sh(["docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}"])
    if rc != 0:
        wsl = "microsoft" in pathlib.Path("/proc/version").read_text().lower() if pathlib.Path("/proc/version").exists() else False
        docker_path = sh(["sh", "-c", "command -v docker"])[1]
        if wsl and docker_path.startswith("/mnt/"):
            report("FIX", "Docker Desktop's WSL integration is off for this Ubuntu",
                   "Docker Desktop, Settings, Resources, WSL integration: switch on this distro, Apply and restart; then " + UP)
        else:
            report("FIX", "Docker engine not reachable", "start Docker (Colima: colima start --cpu 6 --memory 14), then " + UP)
        return finish()
    cpus, mem = (int(x) for x in out.split()[:2])
    need = 11 if LITE else 14
    gb = mem / 1024 ** 3
    if gb + 1 < need:
        report("WARN", f"Docker engine: {cpus} CPUs, {gb:.0f} GB memory; this mode needs about {need} GB",
               f"give Docker at least {need} GB" + ("" if LITE else ", or use light mode: make up LITE=1 (11 GB)"))
    else:
        report("OK", f"Docker engine: {cpus} CPUs, {gb:.0f} GB memory ({'light' if LITE else 'full'} mode)")

    # 2. Docker's own disk: when it fills, databases stop and services loop on errors
    rc, out = sh(["docker", "exec", f"{PROJECT}-ollama-1", "df", "-Pk", "/"])
    if rc != 0:
        rc, out = sh(["docker", "run", "--rm", "--entrypoint", "df", OLLAMA_IMAGE, "-Pk", "/"], 60)
    free = None
    if rc == 0 and len(out.splitlines()) > 1:
        free = int(out.splitlines()[-1].split()[3]) / 1024 ** 2
    if free is None:
        report("WARN", "Docker's own disk: could not measure")
    elif free < 1:
        report("FIX", f"Docker's own disk is full ({free:.1f} GB free): databases stop when it fills",
               "free space (docker system df shows what uses it), then " + RETRY)
    elif free < 5:
        report("WARN", f"Docker's own disk: {free:.1f} GB free; keep at least 5 GB",
               "docker system df shows what uses it")
    else:
        report("OK", f"Docker's own disk: {free:.0f} GB free")

    # 3. Containers of this mode
    services = LITE_SERVICES + ([] if LITE else LANGFUSE_SERVICES)
    down, bad = [], []
    for s in services:
        name = f"{PROJECT}-{s}-1"
        rc, out = sh(["docker", "inspect", "--format",
                      "{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{end}}|{{.RestartCount}}", name])
        if rc != 0:
            down.append(s)
            continue
        status, health, restarts = out.split("|")
        if status != "running" or health == "unhealthy" or int(restarts or 0) > 3:
            what = f"{s}: {status}" + (f", {health}" if health else "") + (f", restarted {restarts} times" if int(restarts or 0) else "")
            report("FIX", what, RETRY)
            bad.append(s)
            rc, logs = sh(["docker", "logs", "--tail", "15", name])
            details.append(f"--- last log lines of {name}\n{mask(logs)}")
    if down:
        report("FIX", "not created or removed: " + ", ".join(down), UP)
    if not down and not bad:
        report("OK", f"all {len(services)} containers running")

    # 4. Gateway and its database
    code, body = http("GET", "/health/readiness", timeout=10)
    if code != 200:
        report("FIX", f"gateway not ready (HTTP {code or 'no answer'})", RETRY)
    else:
        db = json.loads(body).get("db", "?") if body.startswith("{") else "?"
        rc, _ = sh(["docker", "exec", f"{PROJECT}-litellm-db-1", "pg_isready", "-U", "litellm"])
        if db != "connected" or rc != 0:   # readiness can still say connected for a while after the database stops
            report("FIX", f"gateway is up but its database is {'not answering' if rc else db}", RETRY)
        else:
            report("OK", "gateway ready, database answering")

    # 5. Langfuse (full mode only)
    if not LITE:
        code, _ = http("GET", "http://127.0.0.1:3000/api/public/health", timeout=10)
        report("OK" if code == 200 else "FIX", f"Langfuse health: HTTP {code or 'no answer'}", RETRY)

    # 6. Models
    rc, out = sh(["docker", "exec", f"{PROJECT}-ollama-1", "ollama", "list"])
    missing = [m for m in MODELS if m not in out] if rc == 0 else MODELS
    if rc != 0:
        report("FIX", "model server not answering", RETRY)
    elif missing:
        report("FIX", "models missing: " + ", ".join(missing), "make models, then " + UP)
    else:
        report("OK", "3 models present")

    # 7. Team keys
    keys = env_file("clients/keys.env")
    names = ["DATA_SCIENCE_KEY", "OPS_AUTOMATION_KEY", "APP_DEV_KEY"]
    if not all(keys.get(n) for n in names):
        report("FIX", "team keys not created", "make seed")
    else:
        refused = [n for n in names if http("GET", "/v1/models", keys[n], timeout=10)[0] != 200]
        if refused:
            report("FIX", "gateway refused team keys: " + ", ".join(refused), "make seed")
        else:
            report("OK", "3 team keys accepted")

    # 8. One model call through the gateway
    if keys.get("DATA_SCIENCE_KEY"):
        code, body = http("POST", "/v1/chat/completions", keys["DATA_SCIENCE_KEY"],
                          {"model": "roic-fast", "max_tokens": 1, "messages": [{"role": "user", "content": "hi"}]}, 180)
        if code == 200:
            report("OK", "a model answers through the gateway")
        else:
            report("FIX", f"model call failed: HTTP {code or 'no answer'}", RETRY)
            details.append("--- model call answer\n" + mask(body[:600]))

    # 9. Secrets file: private to you, never committed
    envf = ROOT / ".env"
    if envf.is_file():
        tracked = sh(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", ".env"])[0] == 0
        if tracked:
            report("FIX", ".env is tracked by git: its secrets would be pushed", "git rm --cached .env (it stays on disk), then commit")
        elif envf.stat().st_mode & 0o077:
            report("WARN", ".env is readable by other users on this machine", "chmod 600 .env")
        else:
            report("OK", ".env private to you and git-ignored")
    # 10. MCP tool servers
    mk = env_file(".env").get("LITELLM_MASTER_KEY")
    if mk:
        code, body = http("GET", "/v1/mcp/server", mk, timeout=30)
        try:
            d = json.loads(body)
            n = len(d if isinstance(d, list) else d.get("data", []))
        except ValueError:
            n = 0
        report("OK" if n >= 3 else "FIX", f"MCP tool servers registered: {n} of 3", RETRY)
    return finish()


def finish():
    head = f"make doctor, {datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M} UTC"
    verdict = ("HEALTHY: nothing to fix. Prove the controls with make test." if not fixes else
               f"{len(fixes)} to fix. Start with: {fixes[0]}. Then run make doctor again. "
               "If it still fails: make reinstall (keeps the models).")
    text = "\n".join([head, ""] + lines + ["", verdict])
    print(text)
    out = ROOT / "results" / "doctor"
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"doctor-{datetime.datetime.now(datetime.timezone.utc):%Y%m%d-%H%M%S}.txt"
    n = 2
    while f.exists():
        f = f.with_name(f.stem.split("_")[0] + f"_{n}.txt"); n += 1
    f.write_text(mask(text + ("\n\n" + "\n\n".join(details) if details else "")) + "\n")
    print(f"Report saved: {f.relative_to(ROOT)} (keys and secrets masked)")
    return 0 if not fixes else 1


if __name__ == "__main__":
    sys.exit(main())
