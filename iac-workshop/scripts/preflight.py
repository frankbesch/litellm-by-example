#!/usr/bin/env python3
"""Pre-session check: prove every workshop beat works right now, then print GO or NO-GO.

  make preflight             full: every beat twice, plus the break-and-catch beats (about 6 minutes)
  make preflight QUICK=1     every beat once, no break-and-catch (about 2 minutes)

Order:
  1. gateway healthy, team keys present
  2. model keep-alive set to 2 h (models stay loaded through the session); recreates the model server if needed
  3. app-dev restored to baseline (undoes a break left from an earlier run); keys are not replaced
  4. both chat models warmed
  5. every beat run twice (the same result twice proves a beat does not depend on what ran before);
     a passing run is saved as the beat's recorded fallback
  6. Step 7: break a control, watch `make test` fail as predicted, revert, watch it pass
  7. no key-like string in the recorded runs
Exit code 0 = GO.
"""

import os
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import step  # noqa: E402
from steps import BEATS, BREAK, ORDER, PROJECT, REPAIR  # noqa: E402

ROOT = step.ROOT
QUICK = os.environ.get("QUICK") == "1"
KEEP_ALIVE = os.environ.get("PREFLIGHT_KEEP_ALIVE", "2h")
problems, rows = [], []


def sh(cmd, timeout=600):
    try:
        p = subprocess.run(["bash", "-c", cmd], cwd=ROOT, env=step.env(), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout} s"
    return p.returncode, (p.stdout + p.stderr).strip()


def show_failure(r, tail=40):
    """Print why a beat failed and the last lines of its captured output, key-like strings scrubbed."""
    for w in r.get("why") or []:
        print(f"      why: {w}")
    lines = step.scrub(r.get("output") or "").splitlines()
    print(f"      output (last {min(tail, len(lines))} of {len(lines)} lines, keys scrubbed):")
    for line in lines[-tail:]:
        print(f"      | {line}")


def say(ok, what, detail=""):
    print(f"{'OK  ' if ok else 'FAIL'}  {what}" + (f"  ({detail})" if detail else ""), flush=True)
    if not ok:
        problems.append(what)


t_start = time.time()
print("ROIC workshop preflight\n")

# 1
rc, out = sh("curl -s -o /dev/null -w '%{http_code}' --max-time 10 http://127.0.0.1:4000/health/readiness")
say(out == "200", "gateway healthy", f"HTTP {out}")
if out != "200":
    print("\nNO-GO: start the stack first (make up), then rerun make preflight.")
    sys.exit(1)
if not (ROOT / "clients" / "keys.env").exists():
    rc, out = sh("python3 scripts/seed.py")
    say(rc == 0, "team keys created (make seed)")
else:
    say(True, "team keys present")
codes = {v: sh(f"curl -s -o /dev/null -w '%{{http_code}}' --max-time 10 http://127.0.0.1:4000/v1/models "
               f"-H \"Authorization: Bearer ${v}\"")[1] for v in ("DATA_SCIENCE_KEY", "OPS_AUTOMATION_KEY", "APP_DEV_KEY")}
bad = [v for v, c in codes.items() if c == "401"]      # only a key the gateway does not know is replaced
other = [f"{v} HTTP {c}" for v, c in codes.items() if c not in ("200", "401")]
if other:
    say(False, "team keys accepted by the gateway", ", ".join(other) + ". Run make doctor.")
elif bad:
    rc, out = sh("python3 scripts/seed.py")
    say(rc == 0, "stale team keys replaced (make seed)", ", ".join(bad) + " were refused; if Open WebUI is running, run make webui")
else:
    say(True, "team keys accepted by the gateway")

# 2
rc, cur = sh(f"docker exec {PROJECT}-ollama-1 printenv OLLAMA_KEEP_ALIVE")
if cur.strip() != KEEP_ALIVE:
    sh(f"make -s keepalive KEEP_ALIVE={KEEP_ALIVE}", 300)
    rc, cur = sh(f"docker exec {PROJECT}-ollama-1 printenv OLLAMA_KEEP_ALIVE")
say(cur.strip() == KEEP_ALIVE, f"model keep-alive {KEEP_ALIVE}", f"now {cur.strip() or 'unset'}")

# 3
rc, out = sh("python3 scripts/break_control.py revert")
say(rc == 0 and "baseline" in out, "app-dev at baseline", out.splitlines()[-1] if out else "")

# 4
t = time.time()
rc, out = sh("make -s warm", 300)
say(rc == 0 and "warm" in out, "models warm", f"{time.time() - t:.1f} s")

# 5
live = [b for b in ORDER if not BEATS[b].get("mutates")]
for bid in live:
    times, oks = [], []
    # App-dev's own limit is 3 requests/min, shared with Open WebUI: beats that use app-dev's key run once.
    for _ in range(1 if QUICK or BEATS[bid].get("appdev") else 2):
        r = step.run(bid)
        times.append(r["seconds"])
        oks.append(r["ok"])
        if not r["ok"]:
            break  # keep the failing run's output for show_failure
    ok = all(oks)
    rows.append((bid, BEATS[bid]["title"], times, ok))
    budget = 20 if BEATS[bid].get("slow") else 5
    say(ok, f"beat {bid} {BEATS[bid]['title']}",
        " / ".join(f"{x:.1f} s" for x in times) + ("" if max(times) <= budget else f"  SLOW: over {budget} s"))
    if not ok:
        show_failure(r)

# 6
if not QUICK:
    try:
        for bid in (BREAK, REPAIR):
            r = step.run(bid)
            label = (f"beat {bid} break: make test fails on exactly the two predicted checks" if bid == BREAK
                     else f"beat {bid} revert: make test passes")
            say(r["ok"], label, f"{r['seconds']:.0f} s" + ("" if r["ok"] else "; " + "; ".join(r["why"])))
            if not r["ok"]:
                show_failure(r)
    finally:
        rc, out = sh("python3 scripts/break_control.py revert")
        say("baseline" in out, "app-dev left at baseline")

# 7
leaks = [str(f.relative_to(ROOT)) for f in (ROOT / "results" / "console").rglob("*") if f.is_file()
         and re.search(r"sk-[A-Za-z0-9_\-]{8,}", f.read_text(errors="ignore"))]
say(not leaks, "no key-like strings in recorded runs", ", ".join(leaks))

print(f"\n{len(rows)} live beats" + ("" if QUICK else " and 2 break-and-catch beats") + f" checked in {time.time() - t_start:.0f} s.")
if problems:
    print("NO-GO. Fix these, or plan to use the recorded run (make replay-<beat>) for them:")
    for p in problems:
        print(f"  - {p}")
    sys.exit(1)
print("GO. Every beat works live, and each has a labeled recorded fallback.")
