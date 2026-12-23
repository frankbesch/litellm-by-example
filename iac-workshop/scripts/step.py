#!/usr/bin/env python3
"""Run one workshop beat: show the need, the config it relies on, the real command; run it; mark the proof line.

  python3 scripts/step.py 2b              run beat 2b live            (make step-2b)
  python3 scripts/step.py 2b --replay     show the last good recorded run, clearly labeled  (make replay-2b)
  python3 scripts/step.py --list          list steps and beats
  python3 scripts/step.py --demo          walk the main path; Enter runs the next, r replays, s skips, q quits  (make demo;
                                          ALL=1 make demo also walks the optional ✂ beats)
  python3 scripts/step.py --json 2b       machine-readable result (used by the console)
  python3 scripts/step.py --facilitator   write docs/facilitator.md from the step registry

A live run that exits as expected AND shows its proof line is saved to results/console/cache/<beat>.json,
with any key-like string masked. Beats that change the platform are never saved or replayed.
Exit code: 0 if the proof line appeared, 1 if not.
"""

import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from steps import (BEATS, BREAK, GW, ORDER, PROJECT, ORIENTATION, OUTCOME, PATH, REPAIR, STANDIN, START,  # noqa: E402
                   STANDIN_FOOT, STANDIN_HEAD, STEPS, TERMS)

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "results" / "console" / "cache"
COLIMA = pathlib.Path.home() / ".colima" / "default" / "docker.sock"
TTY = sys.stdout.isatty()
SECRET = re.compile(r"sk-[A-Za-z0-9_\-]{6,}|Bearer\s+[A-Za-z0-9_\-\.]{12,}")


def c(code, s):
    return f"\033[{code}m{s}\033[0m" if TTY else s


def scrub(text):
    return SECRET.sub(lambda m: m.group(0)[:3] + "•••", text)


def env():
    e = dict(os.environ, GW=GW, ROIC_PROJECT=PROJECT)
    if "DOCKER_HOST" not in e and COLIMA.exists():
        e["DOCKER_HOST"] = f"unix://{COLIMA}"
    for f in ("clients/keys.env", "clients/demo-keys.env"):
        p = ROOT / f
        if p.exists():
            e.update(l.split("=", 1) for l in p.read_text().splitlines() if "=" in l)
    return e


def config_excerpt(path, anchor, n):
    """Return (first line number, lines) for the n lines starting at the anchor text."""
    p = ROOT / path
    text = p.read_text()
    i = text.find(anchor)
    if i < 0:
        return 0, [f"(anchor not found in {path}: {anchor!r})"]
    start = text.count("\n", 0, i) + 1
    lines = text.splitlines()[start - 1:start - 1 + n]
    return start, lines


def inputs(beat_id, given=None):
    """Your-turn values: given (console/demo) > environment (make step-2d TEAM=...) > default. Raises ValueError."""
    vals = {}
    for i in BEATS[beat_id].get("inputs", []):
        v = str((given or {}).get(i["name"]) or os.environ.get(i["name"]) or i["default"])
        if i["choices"] is not None and v not in i["choices"]:
            raise ValueError(f"{i['label']} must be one of: {', '.join(i['choices'])}")
        if i["choices"] is None and not (0 < len(v) <= 500):
            raise ValueError(f"{i['label']} must be 1 to 500 characters")
        vals[i["name"]] = v
    return vals


def run(beat_id, timeout=420, given=None):
    b = BEATS[beat_id]
    t0 = time.time()
    try:
        vals = inputs(beat_id, given)
    except ValueError as e:
        return {"beat": beat_id, "ok": False, "why": [str(e)], "rc": 2, "seconds": 0, "output": str(e), "proof": None,
                "at": time.strftime("%Y-%m-%d %H:%M"), "live": True}
    try:
        p = subprocess.run(["bash", "-c", "set -o pipefail; " + b["cmd"]], cwd=ROOT, env=dict(env(), **vals), capture_output=True,
                           text=True, timeout=timeout)
        out, rc = p.stdout + p.stderr, p.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = (e.stdout or "") if isinstance(e.stdout, str) else "", 124
        out += f"\n(timed out after {timeout} s)"
    out = scrub("\n".join(l for l in out.splitlines() if "Warning" not in l and "warnings.warn" not in l))
    lines = out.splitlines()
    proof = next((l for l in lines if re.search(b["proof"], l)), None)
    why = []
    if proof is None:
        why.append(f"no line matches /{b['proof']}/")
    want_rc = b.get("rc", 0)
    if want_rc != "any" and rc != want_rc:
        why.append(f"exit code {rc}, expected {want_rc}")
    defaults = all(vals[i["name"]] == i["default"] for i in b.get("inputs", []))
    for rx in b.get("require", []) + (b.get("require_default", []) if defaults else []):
        if not any(re.search(rx, l) for l in lines):
            why.append(f"missing a line matching /{rx}/")
    for rx, n in b.get("count", []):
        k = sum(1 for l in lines if re.search(rx, l))
        if k != n:
            why.append(f"{k} lines match /{rx}/, expected exactly {n}")
    res = {"beat": beat_id, "ok": not why, "why": why, "rc": rc, "seconds": round(time.time() - t0, 1),
           "output": out.strip(), "proof": proof, "at": time.strftime("%Y-%m-%d %H:%M"), "live": True, "inputs": vals}
    if res["ok"] and not b.get("mutates") and defaults:   # a your-turn run with the room's values is not the fallback
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / f"{beat_id}.json").write_text(json.dumps(res, indent=1))
    return res


def replay(beat_id):
    f = CACHE / f"{beat_id}.json"
    if BEATS[beat_id].get("mutates"):
        return {"beat": beat_id, "ok": False, "live": False, "output": "", "proof": None,
                "error": "this beat changes the platform; it is never replayed. Run it live, or skip it."}
    if not f.exists():
        return {"beat": beat_id, "ok": False, "live": False, "output": "", "proof": None,
                "error": "no recorded run yet: run `make preflight` first."}
    return dict(json.loads(f.read_text()), live=False)


def before_parts(b):
    """The before line as (what the command does, the 'Watch ...' part)."""
    does, _, watch = b.get("before", "").partition("; watch ")
    return (does + "." if watch else does), ("Watch " + watch if watch else "")


def orientation():
    """Shown before the first command: the outcome, the customer, the essential terms, $GW and key names, and the laptop-vs-platform stand-in table."""
    for o in ORIENTATION:
        print(c("1", f"\n{o['title']}"))
        for p in (o.get("notes", []) if os.environ.get("NOTES") == "1" else []):
            print("  - " + p)
        if o.get("table"):
            print(c("2", "  " + " | ".join(STANDIN_HEAD)))
            for r in STANDIN:
                print("  " + " | ".join(r))
            print(c("2", "  " + STANDIN_FOOT))
    print()


def header(b, practice=False):
    s = b["step"]
    print(c("2", f"Step {s['id']} · {s['title']} · beat {b['id']}"))
    print(c("1", b["title"]))
    print(c("2", f"Need: {s['need']} · Owner: {s['owner']}"))
    for path, anchor, n in b["config"]:
        start, lines = config_excerpt(path, anchor, n)
        print(c("2", f"── {path}:{start}"))
        for k, l in enumerate(lines):
            print(c("36", f"{start + k:>4}  {l}"))
    print(c("2", "── command"))
    print(c("33", "$ " + b["cmd"]))
    does, watch = before_parts(b)
    if does:   # practice mode holds the "Watch" sentence back until after the guess, so the prediction stays honest
        print(c("1;36", "Before you run: ") + (does if practice else b["before"]))


PATH_STAGES = ["auth", "limits", "gate1", "router", "gate2", "spend", "callbacks"]
STAGE_LABEL = {"gate1": "GATE 1", "gate2": "GATE 2"}
STAGE_OFF = {"tool-gate": "tool gate: the agent's tool call, checked by the gateway",
             "platform": "platform: not one request (startup, tests, landing, break/repair)"}


def stage_strip(b):
    """Practice mode: one line showing where the beat sits on the request path."""
    st = b.get("stage", "platform")
    if st in STAGE_OFF:
        return c("2", "Stage · ") + c("1", STAGE_OFF[st])
    parts = []
    for s in PATH_STAGES:
        name = STAGE_LABEL.get(s, s)
        parts.append(c("1", f"[{name}]") if s == st else c("2", name.lower()))
    return " · ".join(parts)


def show(b, res, max_lines=40, guess=None):
    if not res.get("live"):
        if res.get("error"):
            print(c("31", res["error"]))
            return
        print(c("7;33", f" RECORDED {res['at']}, not live "))
    lines = res["output"].splitlines()
    for l in lines[-max_lines:]:
        print(c("1;32", "▶ " + l) if l == res["proof"] else "  " + l)
    if res["ok"]:
        print(c("32", f"✓ You just saw: {b['expect']}") + c("2", f"  ({res.get('seconds', '-')} s)"))
    else:
        print(c("31", "✗ Not proven: " + "; ".join(res.get("why") or ["proof line missing"])
                + ("" if b.get("mutates") else ". Press r to show the recorded run.")))
    print(c("2", f"Boundary: {b['boundary']}"))
    if b.get("onplatform"):
        print(c("36", b["onplatform"]))
    if b.get("show"):
        print(c("1;36", f"▣ Switch screens: {b['show']}"))
    if b.get("notes") and os.environ.get("NOTES") == "1":   # facilitator notes: make demo NOTES=1
        print(c("1", "Facilitator notes:"))
        for n in b["notes"]:
            print(f"  - {n}")


def practice_after(b, guess):
    """Practice mode: the guess (always), and the likely questions with where each answer is."""
    print(c("1;35", f"Your guess: {guess}"))
    if b.get("ask"):
        print(c("1", "Likely questions:"))
        for q, where in b["ask"]:
            print(f"  - {q} (see: {where})")


# Break/repair state shared by `make demo` and the console. The platform is marked dirty BEFORE the breaking
# command runs (an interrupt mid-break still counts) and cleared only when the repair beat proves the baseline.
DIRTY = False


def run_tracked(beat_id, **kw):
    global DIRTY
    if beat_id == BREAK:
        DIRTY = True
    res = run(beat_id, **kw)
    if beat_id == REPAIR:
        DIRTY = not res["ok"]
    return res


def repair_if_dirty():
    """If the break beat ran and no proven repair followed, revert now. Returns a message, or None if clean."""
    global DIRTY
    if not DIRTY:
        return None
    try:
        p = subprocess.run(["python3", "scripts/break_control.py", "revert"], cwd=ROOT, env=env(),
                           capture_output=True, text=True, timeout=120)
        rc, msg = p.returncode, (p.stdout.strip() or p.stderr.strip())
    except (OSError, subprocess.TimeoutExpired) as e:
        rc, msg = 1, str(e)
    if rc == 0:
        DIRTY = False
        return f"Step {BEATS[BREAK]['step']['id']} was left broken; reverted: {msg}"
    return (f"Step {BEATS[BREAK]['step']['id']} was left broken and the revert FAILED ({msg}). "
            "Run: python3 scripts/break_control.py revert")


def demo():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # so the finally block below still reverts
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(129))
    walk = ORDER if os.environ.get("ALL") == "1" else PATH
    print(c("1", "ROIC workshop. Enter: run the beat · r: show recorded run · s: skip · q: quit"))
    if walk is PATH:
        print(c("2", f"The main path: {len(PATH)} beats. ALL=1 adds the optional ones: "
                     + " ".join(x for x in ORDER if x not in PATH)))
    orientation()
    practice = os.environ.get("PRACTICE") == "1"
    try:
        for bid in walk:
            b = BEATS[bid]
            header(b, practice)
            guess = None
            if practice:
                print(stage_strip(b))
                try:
                    guess = input(c("1;35", f"Predict: {b.get('predict', '')} ")).strip()
                except EOFError:
                    return
                if before_parts(b)[1]:
                    print(c("1;36", before_parts(b)[1]))
            while True:
                try:
                    k = input(c("2", "[Enter/r/s/q] ")).strip().lower()
                except EOFError:
                    k = "q"
                if k == "q":
                    return
                if k == "s":
                    break
                if k == "r":
                    show(b, replay(bid))
                    if practice:
                        practice_after(b, guess)
                    if not BEATS[bid].get("mutates"):
                        print(c("2", "Enter runs it live again · s moves on"))
                    continue
                given = {}
                for i in b.get("inputs", []):
                    hint = f" ({' / '.join(i['choices'])})" if i["choices"] else ""
                    try:
                        given[i["name"]] = input(c("1;35", f"Your turn · {i['label']}{hint} [{i['default']}]: ")).strip()
                    except EOFError:
                        return
                print(c("2", "running…"), flush=True)
                res = run_tracked(bid, given=given)
                show(b, res)
                if practice:
                    practice_after(b, guess)
                if res["ok"]:
                    break
                print(c("2", "Still on this beat: Enter retries · r shows the recorded run · s moves on"))
            print()
    finally:
        msg = repair_if_dirty()
        if msg:
            print(c("33" if not DIRTY else "1;31", msg))


def facilitator():
    out = ["# Facilitator notes: ROIC LiteLLM workshop", "",
           "Generated from `scripts/steps.py` by `make facilitator`. Edit the registry, not this file.", "",
           "## Set up once (needs internet for make models and the first image pulls)", "",
           "Measured once: on a fresh GitHub-hosted x86_64 runner (2 vCPU, 7 GB RAM), LITE=1 with all three models, "
           "clone to ALL CHECKS PASSED (22 of 22, 5 of 5) took about 6 minutes (6 min 1 s of lab steps), including image and model downloads on a "
           "datacenter network (run 43439254026, 2026-11-13). A home network will be slower.", "",
           "```bash", "make check    # tools, Docker size, disk, free ports; downloads nothing",
           "make models   # 3 local models, about 4.3 GB", "make up       # start the stack; ends with READY",
           "make seed     # three teams and their keys (clients/keys.env)", "make preflight   # GO or NO-GO", "```", "",
           "**The `make step-<id>` targets are the source of truth.** To paste a beat's raw command into your own shell instead, "
           "first run: `export GW=http://127.0.0.1:4000; set -a; . clients/keys.env; set +a` (and on Colima, "
           "`export DOCKER_HOST=unix://$HOME/.colima/default/docker.sock`).", "",
           "**Run from `make console` (one browser window). Keep the run card and this file at hand for Q&A lookup by beat id. "
           "`make demo` is the fallback; `make practice` is for practice runs.**", "",
           "**Before each session:** `make preflight` (GO/NO-GO, warms models, sets keep-alive to 2 h, fills the replay cache).",
           "**During:** `make demo` (terminal) or `make console` (browser, http://127.0.0.1:4100). "
           "Every beat is also `make step-<id>`; a recorded run is `make replay-<id>`, always labeled RECORDED.",
           "**Each beat:** the need, the config, the \"before you run\" line, the command, the ▶ proof line, then \"You just saw\". "
           "The boundary shows on screen for every beat.", "",
           f"**Outcome, shown first and at the end:** {OUTCOME}", "",
           "| Step | Need | Owner | Beats on the main path |", "|---|---|---|---|"]
    out += [f"| {s['id']}. {s['title']} | {s['need']} | {s['owner']} | "
            + " ".join(b["id"] for b in s["beats"] if not b.get("cut")) + " |" for s in STEPS]
    cuts = [x for x in ORDER if x not in PATH]
    out += [f"\nThe main path is {len(PATH)} beats.", "",
            f"**Optional beats (✂), off the main path:** {', '.join(cuts)}. Each still runs (`make step-<id>`) and preflight "
            "still checks it. 1a is folded into 1b, 2a into 2b, 3b into 3c, 5c into 5a. 3d and 4d are cut for time "
            "(5a shows the tool charge; 4a to 4c show block, mask and the limit). 1d, 2c and 5b are for questions. "
            "The console's arrow keys and `make demo` skip them; `ALL=1 make demo` walks every beat.", "",
            "## Orientation: before the first command (inside Step 0)", "",
            "The console shows two screens, \"Start here\" and the terms with the laptop-vs-platform table; "
            "the outcome is the first thing on the first screen.", ""]
    for o in ORIENTATION:
        out += [f"### Screen: {o['title']}", ""] + [f"- {p}" for p in o.get("notes", [])] + [""]
        if o.get("kind") == "start":
            out += ["On screen: the eight steps with need and owner, how to read a run, and the links to keep: "
                    + "; ".join(f"{t} ({h})" for t, h in START["links"]) + ".", "",
                    "Summary: " + " ".join(f"**{t}:** {d}" for t, d in START["summary"]), ""]
        if o.get("table"):
            out += ["On screen (rows from `docs/platform-landing.md`, section 1; \"confirm\" markers kept):", "",
                    "| " + " | ".join(STANDIN_HEAD) + " |", "|---|---|---|---|"]
            out += ["| " + " | ".join(r) + " |" for r in STANDIN]
            out += ["", STANDIN_FOOT, ""]
    out += ["## Terms: each defined once, in plain words, at first use", "",
            "| Term | Plain words | First used |", "|---|---|---|"]
    out += [f"| {a} | {d} | {w} |" for a, d, w in TERMS]
    out.append("")
    for s in STEPS:
        out += [f"## Step {s['id']}. {s['title']}", "",
                f"**Need:** {s['need']}. **Owner:** {s['owner']}.", "", f"**Value:** {s.get('value', '')}", ""]
        for b in s["beats"]:
            out += [f"### {b['id']}. {b['title']}" + (" (changes the platform)" if b.get("mutates") else "")
                    + (" (✂ optional, off the main path)" if b.get("cut") else ""), "",
                    f"- **Before you run:** {b['before']}",
                    f"- **Run:** `make step-{b['id']}`" + ("" if b.get("mutates") else f" · recorded: `make replay-{b['id']}`"),
                    f"- **Point at:** the line matching `{b['proof']}`",
                    f"- **Land:** You just saw {b['expect']}",
                    f"- **Boundary (on screen):** {b['boundary']}"]
            out += [f"- **Note:** {n}" for n in b.get("notes", [])]
            if b.get("onplatform"):
                out.append(f"- **{b['onplatform'].split(':', 1)[0]}:**{b['onplatform'].split(':', 1)[1]}")
            if b.get("show"):
                out.append(f"- **Switch screens:** {b['show']}")
            if b.get("slow"):
                out.append("- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.")
            for i in b.get("inputs", []):
                out.append(f"- **Your turn, {i['label']}:** " + (" / ".join(f"`{x}`" for x in i["choices"]) if i["choices"]
                           else "free text, up to 500 characters") + f" (default `{i['default']}`; "
                           f"`make step-{b['id']} {i['name']}=...`)")
            for q, where in b.get("ask", []):
                out.append(f"- **Q:** {q} **See:** {where}")
            out += ["", "```bash", b["cmd"], "```", ""]
    out += ["## If something breaks", "",
            "- A beat shows ✗: press `r` (or `make replay-<id>`); the output is labeled RECORDED with its time. Never present a recorded run as live.",
            "- Models slow or cold: `make warm`, then continue. Preflight sets the keep-alive to 2 hours.",
            "- Gateway down: `make up` (about 1 minute), then `make preflight`.",
            "- Left broken after the break beat (Step 7): `python3 scripts/break_control.py revert` (`make demo`, `make console` and `make preflight` try this on exit, including Ctrl-C, and say if it failed; a killed process or a lost machine does not, so check app-dev's models after any crash).",
            "- Optional extra (cut first): `make webui`, sign in as dev@roic.example, show the model list and an SSN refused in the chat. Lab guide: \"Optional: the app developer's view\".",
            "- Optional extra: Langfuse at http://127.0.0.1:3000 shows each call's trace with team, tokens and cost.", ""]
    (ROOT / "docs" / "facilitator.md").write_text("\n".join(out))
    print("wrote docs/facilitator.md")


def run_card():
    """One page for the facilitator: step, its value line, its beats and what to watch. The workshop, step by step."""
    import html as h

    def cue(b):   # the short form of the before line: "watch the last line"
        return before_parts(b)[1].split(": ")[0].rstrip(".").replace("Watch", "watch", 1)

    def marks(b):
        return (" ✱" if b.get("inputs") else "") + (" ⚠" if b.get("mutates") else "") + (" ▣" if b.get("show") else "")

    orient = ("Orientation (console \"Start here\"): the outcome → ROIC's three teams → gateway and LiteLLM → key → model name → agent and MCP "
              "→ ▶ proof line → $GW, _KEY names → laptop vs platform table")
    rows, md = [], ["# Run card: ROIC LiteLLM workshop", "",
                    f"Generated from `scripts/steps.py` by `make run-card`. The workshop: {len(PATH)} beats on the main path. "
                    "Questions any time.", "",
                    f"**Open:** {OUTCOME}", "",
                    "| Step | Value | Beats: what the command does, then → what to watch |", "|---|---|---|"]
    for st in STEPS:
        live = [b for b in st["beats"] if not b.get("cut")]
        cut = [b["id"] for b in st["beats"] if b.get("cut")]
        hb = "<br>".join(f"<b>{b['id']}</b> {h.escape(b['title'])}{marks(b)} <span class=w>→ {h.escape(cue(b))}</span>"
                         + (" <span class=pc>· On the platform line</span>" if b.get("onplatform") else "") for b in live)
        mb = " · ".join(f"{b['id']} {b['title']}{marks(b)} → {cue(b)}" + (" (+ On the platform line)" if b.get("onplatform") else "")
                        for b in live)
        if st["id"] == "0":
            hb, mb = f"<span class=or>{h.escape(orient)}</span><br>" + hb, orient + " · " + mb
        if cut:
            hb += f"<br><span class=x>✂ optional: {' '.join(cut)}</span>"
            mb += f" · ✂ optional: {' '.join(cut)}"
        rows.append(f"<tr><td><b>{st['id']}. {h.escape(st['title'])}</b><br><span class=n>{h.escape(st['need'])}"
                    f" · {h.escape(st['owner'])}</span></td><td class=val><span class=v>{h.escape(st.get('value', ''))}</span></td><td class=b>{hb}</td></tr>")
        md.append(f"| {st['id']}. {st['title']} ({st['need']} · {st['owner']}) | **{st.get('value', '')}** | {mb} |")
    legend = ("✱ your turn: the room picks · ⚠ changes the platform (7a breaks, 7b repairs) · ✂ optional, off the main path "
              "(→ skips it; click it in the map to run it) · ▣ switch to the Admin UI")
    md += ["", legend, "",
           f"**End:** the console shows the outcome again on {REPAIR}.",
           "", "**If a beat fails:** press r (labeled RECORDED), move on. Never present a recorded run as live."]
    page = f"""<!doctype html><html><head><meta charset=utf-8><title>Run card: ROIC LiteLLM workshop</title><style>
@page{{size:11in 8.5in;margin:0}}*{{box-sizing:border-box;margin:0;padding:0}}
body{{font:8.2pt/1.1 "Avenir Next",Helvetica,sans-serif;color:#22232E;background:#F1F1F9}}
.p{{width:11in;height:8.4in;overflow:hidden;padding:.18in .45in;display:flex;flex-direction:column}}
h1{{font-size:14pt}}.sub{{color:#5C5F78;margin:1px 0 4px}}.o{{background:#22232E;color:#F1F1F9;padding:3px 10px;margin-bottom:4px}}
table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;vertical-align:top;padding:1.5px 6px;border-bottom:1px solid #D0D2E6}}
th{{font-size:7pt;letter-spacing:.12em;text-transform:uppercase;color:#5C5F78;background:#E4E5F3}}
td.c{{font:600 9pt "IBM Plex Mono",Menlo,monospace;white-space:nowrap;color:#2E5F5A}}.n{{color:#5C5F78;font-size:7.6pt}}
td.val{{font-size:8.2pt;width:27%}}td.b{{font-size:7.9pt;color:#22232E;width:46%}}.w{{color:#2E5F5A}}.pc,.x{{color:#5C5F78;font-size:7.4pt}}.or{{font-weight:600}}
.d{{color:#5C5F78;font-style:italic;font-size:8pt}}.v{{color:#2E5F5A;font-weight:600;font-size:7.9pt}}.f{{margin-top:4px;font-size:8pt}}.f b{{color:#2E5F5A}}</style></head><body><div class=p>
<h1>Run card · ROIC LiteLLM workshop</h1><div class=sub>The workshop: {len(PATH)} beats on the main path · questions any time · generated from scripts/steps.py</div>
<div class=o><b>Open:</b> {h.escape(OUTCOME)}</div>
<table><tr><th>Step · need · owner</th><th>Value</th><th>Beats: what the command does, then → what to watch</th></tr>{''.join(rows)}</table>
<div class=f><b>End:</b> the console shows the outcome again on {REPAIR}.<br>{h.escape(legend)} ·
<b>If a beat fails:</b> press r (labeled RECORDED), move on.</div><div id=end></div></div></body></html>"""
    (ROOT / "docs" / "run-card.html").write_text(page)
    (ROOT / "docs" / "run-card.md").write_text("\n".join(md) + "\n")
    print("wrote docs/run-card.md and docs/run-card.html")


def main():
    a = sys.argv[1:]
    if not a or a == ["--list"]:
        for s in STEPS:
            print(f"Step {s['id']}. {s['title']}")
            for b in s["beats"]:
                print(f"   {b['id']}  {b['title']}" + ("  [changes the platform]" if b.get("mutates") else "")
                      + ("  [✂ optional, off the main path]" if b.get("cut") else ""))
        return 0
    if a == ["--orientation"]:
        orientation()
        return 0
    if a == ["--demo"]:
        demo()
        return 0
    if a == ["--facilitator"]:
        facilitator()
        return 0
    if a == ["--run-card"]:
        run_card()
        return 0
    as_json = "--json" in a
    rep = "--replay" in a
    ids = [x for x in a if not x.startswith("--")]
    if len(ids) != 1 or ids[0] not in BEATS:
        print(f"unknown beat; one of: {' '.join(ORDER)}", file=sys.stderr)
        return 2
    bid = ids[0]
    res = replay(bid) if rep else run(bid)
    if as_json:
        print(json.dumps(res))
    else:
        header(BEATS[bid])
        show(BEATS[bid], res)
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
