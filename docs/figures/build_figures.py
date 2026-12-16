#!/usr/bin/env python3
"""Build the README figures as light and dark SVGs.

Run: python3 docs/figures/build_figures.py
Colors and fonts are Quoin v3 tokens in quoin_tokens.json; refresh them with
  python3 docs/figures/build_figures.py --sync <path to quoin/dist/quoin_tokens.py>
Writes docs/figures/<name>-light.svg and <name>-dark.svg. The facts come from
iac-workshop/scripts/seed.py (teams), iac-workshop/scripts/steps.py (steps) and a
gate log in iac-workshop/results/ (checks).
"""
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TOKENS_JSON = HERE / "quoin_tokens.json"   # Quoin v3 color and type tokens, copied verbatim by --sync
ROLES = ("paper", "card", "tint", "rule", "rule2", "ink", "ink2", "accent", "ai", "m1", "m2", "risk",
         "strategy", "data", "governance", "font-sans-web", "font-mono")
WASH = {"light": 0.10, "dark": 0.16}         # fill-opacity of a pigment wash over the card


def load_themes():
    import json
    tok = json.loads(TOKENS_JSON.read_text())
    themes = {}
    for name in ("light", "dark"):
        q = tok[name]
        w = WASH[name]
        themes[name] = dict(
            bg=q["paper"], card=q["card"], chip=q["tint"], rule=q["rule"], ink=q["ink"], ink2=q["ink2"],
            gateline=q["ai"], gate=f'{q["ai"]}@{w}', model=q["accent"], modelbg=f'{q["accent"]}@{w}',
            tool=q["m2"], toolbg=f'{q["m2"]}@{w}', bad=q["risk"], badbg=f'{q["risk"]}@{w}',
            ok=q["m1"], okbg=f'{q["m1"]}@{w}',
            solid_ok=(name == "light"))   # light m1 is a deep green: a pass reads greener as a solid box
    q = lambda s: s.replace('"', "'")   # the stacks go inside a double-quoted SVG attribute
    return themes, q(tok["light"]["font-sans-web"]), q(tok["light"]["font-mono"]), tok["stamp"]


def sync(src):
    """Copy the needed roles from Quoin's generated quoin_tokens.py (no hand-picked values)."""
    import json, runpy
    m = runpy.run_path(src)
    out = {"stamp": f'Quoin v3 tokens {m["VERSION"]}, release {m["RELEASE"]}', "light": {r: m["LIGHT"][r] for r in ROLES}, "dark": {r: m["DARK"][r] for r in ROLES}}
    TOKENS_JSON.write_text(json.dumps(out, indent=1) + "\n")
    print("synced", TOKENS_JSON.name, "from", m["STAMP"])


THEMES, FONT, MONO, STAMP = load_themes() if TOKENS_JSON.exists() else ({}, "", "", "")


def paint(fill):
    """'#hex@0.1' -> fill="#hex" fill-opacity="0.1"; '#hex' -> fill="#hex"."""
    if "@" in fill:
        c, o = fill.split("@")
        return f'fill="{c}" fill-opacity="{o}"'
    return f'fill="{fill}"'


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg(w, h, body, t, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" aria-label="{esc(title)}" font-family="{FONT}">\n<title>{esc(title)}</title>\n'
            f'<rect width="{w}" height="{h}" rx="14" fill="{t["bg"]}"/>\n{body}\n</svg>\n')


def text(x, y, s, size=14, fill="#000", weight=400, anchor="start", mono=False):
    fam = f' font-family="{MONO}"' if mono else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}"{fam}>{esc(s)}</text>')


def box(x, y, w, h, fill, stroke, r=10, sw=1.5, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    s = f' stroke="{stroke}" stroke-width="{sw}"' if sw else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" {paint(fill)}{s}{d}/>'


def arrow_defs(t):
    out = []
    for name, col in (("a-ink", t["ink2"]), ("a-gate", t["gateline"]), ("a-bad", t["bad"]), ("a-tool", t["tool"]), ("a-model", t["model"])):
        out.append(f'<marker id="{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                   f'<path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>')
    return "<defs>" + "".join(out) + "</defs>"


def line(x1, y1, x2, y2, col, marker=None, dash=None, sw=1.6):
    m = f' marker-end="url(#{marker})"' if marker else ""
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{col}" stroke-width="{sw}" fill="none"{m}{d}/>'


def chip(x, y, s, fg, bg, size=12, mono=False, pad=8, stroke=None):
    """A pill: a pigment wash with a pigment outline; the label stays ink so it keeps 4.5:1 in both themes."""
    w = int(len(s) * size * (0.62 if mono else 0.56)) + 2 * pad
    return box(x, y, w, size + 10, bg, stroke or bg, r=(size + 10) / 2, sw=1 if stroke else 0) + text(x + pad, y + size + 2, s, size, fg, 500, mono=mono), w


TEAMS = ["data science", "ops automation", "app dev"]


# 1. Before and after -----------------------------------------------------------------
def before_after(t):
    W, H = 1000, 420
    b = [arrow_defs(t)]
    for i, (title, x) in enumerate((("Without a gateway", 20), ("With one governed gateway", 510))):
        b.append(box(x, 20, 470, 380, t["card"], t["rule"], r=12))
        b.append(text(x + 20, 52, title, 17, t["ink"], 700))
    # left: tangle
    ends = [("hosted model API", t["badbg"], t["bad"]), ("local model server", t["modelbg"], t["model"]),
            ("ticket tool", t["toolbg"], t["tool"]), ("docs tool", t["toolbg"], t["tool"])]
    ty = [100, 200, 300]
    ey = [80, 160, 240, 320]
    for i, name in enumerate(TEAMS):
        b.append(box(40, ty[i], 130, 50, t["chip"], t["rule"]))
        b.append(text(105, ty[i] + 30, name, 14, t["ink"], 600, "middle"))
    for j, (name, bg, fg) in enumerate(ends):
        b.append(box(320, ey[j], 150, 48, bg, fg))
        b.append(text(395, ey[j] + 29, name, 13, t["ink"], 600, "middle"))
    links = [(0, 0), (0, 1), (0, 3), (1, 1), (1, 2), (1, 0), (2, 0), (2, 3)]
    for i, j in links:
        b.append(line(170, ty[i] + 25, 318, ey[j] + 24, t["ink2"], "a-ink", sw=1.2))
    b.append(text(40, 388, "Own keys per team. No shared limits, filters or cost view.", 13, t["bad"], 600))
    # right: hub
    gx, gy, gw, gh = 680, 110, 130, 210
    for i, name in enumerate(TEAMS):
        b.append(box(530, ty[i], 120, 50, t["chip"], t["rule"]))
        b.append(text(590, ty[i] + 30, name, 14, t["ink"], 600, "middle"))
        b.append(line(650, ty[i] + 25, gx - 2, ty[i] + 25, t["gateline"], "a-gate", sw=2))
    b.append(box(gx, gy - 30, gw, gh + 60, t["gate"], t["gateline"], r=12, sw=2))
    b.append(text(gx + gw / 2, gy - 6, "LiteLLM", 16, t["ink"], 700, "middle"))
    b.append(text(gx + gw / 2, gy + 12, "gateway", 13, t["ink2"], 500, "middle"))
    for k, c in enumerate(["virtual keys", "budgets, limits", "guardrails", "tool grants", "cost per call"]):
        cy = gy + 30 + k * 34
        b.append(box(gx + 12, cy, gw - 24, 26, t["card"], t["gateline"], r=13, sw=1))
        b.append(text(gx + gw / 2, cy + 18, c, 12, t["ink"], 600, "middle"))
    right = [("local models", t["modelbg"], t["model"], 120), ("tool servers", t["toolbg"], t["tool"], 240)]
    for name, bg, fg, y in right:
        b.append(box(850, y, 120, 56, bg, fg))
        b.append(text(910, y + 33, name, 13, t["ink"], 600, "middle"))
        b.append(line(gx + gw, y + 28, 848, y + 28, fg, "a-model" if fg == t["model"] else "a-tool", sw=2))
    b.append(text(530, 388, "One URL, one rule set, and spend recorded per team.", 13, t["ok"], 600))
    return svg(W, H, "\n".join(b), t, "Without a gateway, each team wires its own endpoints; with LiteLLM, every call goes through one governed gateway")


# 2. Teams -----------------------------------------------------------------------------
TEAM_DATA = [
    ("data-science", ["roic-reasoning", "roic-fast", "roic-embed", "roic-fast-openai"], "$5.00", 60, ["docs"]),
    ("ops-automation", ["roic-reasoning", "roic-fast"], "$2.00", 30, ["docs", "tickets", "status"]),
    ("app-dev", ["roic-fast", "roic-embed"], "$1.00", 3, ["docs"]),
]


def teams(t):
    W, H = 1000, 330
    b = []
    cw = 308
    for i, (name, models, budget, rpm, tools) in enumerate(TEAM_DATA):
        x = 20 + i * (cw + 18)
        b.append(box(x, 20, cw, 290, t["card"], t["rule"], r=12))
        b.append(text(x + 20, 54, name, 18, t["ink"], 700, mono=True))
        b.append(text(x + 20, 86, "Models", 12, t["ink2"], 600))
        cx, cy = x + 20, 94
        for m in models:
            if cx + len(m) * 7.5 + 16 > x + cw - 10:
                cx, cy = x + 20, cy + 28
            s, w = chip(cx, cy, m, t["ink"], t["modelbg"], 12, mono=True, stroke=t["model"])
            b.append(s)
            cx += w + 6
        y0 = 176
        b.append(text(x + 20, y0, "Budget per 30 days", 12, t["ink2"], 600))
        b.append(text(x + 20, y0 + 26, budget, 22, t["ink"], 700))
        b.append(text(x + 170, y0, "Requests per minute", 12, t["ink2"], 600))
        b.append(text(x + 170, y0 + 26, str(rpm), 22, t["ink"], 700))
        b.append(text(x + 20, y0 + 62, "MCP tool servers", 12, t["ink2"], 600))
        cx = x + 20
        for tool in tools:
            s, w = chip(cx, y0 + 70, tool, t["ink"], t["toolbg"], 12, mono=True, stroke=t["tool"])
            b.append(s)
            cx += w + 6
    return svg(W, H, "\n".join(b), t, "Three teams with different models, budgets, rate limits and tools, all set by scripts/seed.py")


# 3. Checks ----------------------------------------------------------------------------
GROUPS = [("G1", "One entry point", "network isolation, no key, no entry"),
          ("G2", "Team rights", "models per team, rate limit"),
          ("G3", "Agent tools", "tool grants per team"),
          ("G4", "Compliance", "block, mask, check, tool args"),
          ("G5", "Budgets", "key and team budgets"),
          ("AUDIT", "Auditor", "spend records, a trace, team settings")]


def checks(t, log):
    rows = [l for l in log.read_text().splitlines() if re.match(r"^(PASS|FAIL|SKIP)\s", l)]
    counts = {}
    for r in rows:
        parts = r.split()
        g = "AUDIT" if parts[1] == "AUDIT" else parts[1]
        counts.setdefault(g, []).append(parts[0])
    total = sum(len(v) for v in counts.values())
    passed = sum(v.count("PASS") for v in counts.values())
    run = re.search(r"run-(\d{8})-\d+", log.read_text())
    day = f"{run.group(1)[:4]}-{run.group(1)[4:6]}-{run.group(1)[6:]}" if run else ""
    W = 1000
    H = 120 + 52 * len(GROUPS)
    b = [text(24, 46, f"{passed} of {total} checks pass", 22, t["ink"], 700),
         text(24, 72, f"make test on a fresh clone, {day}. Each square is one live check; any failure exits nonzero.", 13, t["ink2"], 500)]
    for i, (g, name, what) in enumerate(GROUPS):
        y = 100 + i * 52
        res = counts.get(g, [])
        b.append(text(24, y + 26, g, 13, t["ink2"], 700, mono=True))
        b.append(text(90, y + 26, name, 15, t["ink"], 600))
        for k, r in enumerate(res):
            ok = r == "PASS"
            # Dark: a green tick in a green outline on the plain card (a green wash under green text falls
            # below 4.5:1). Light: a solid m1 box with a card-colored tick, since light m1 is nearly black as a line.
            solid = ok and t["solid_ok"]
            fill = t["ok"] if solid else t["card"] if ok else t["badbg"]
            glyph = t["card"] if solid else t["ok"] if ok else t["ink"]
            b.append(box(250 + k * 40, y + 6, 30, 30, fill, t["ok"] if ok else t["bad"], r=6, sw=1.5))
            b.append(text(250 + k * 40 + 15, y + 27, "✓" if ok else "✕", 15, glyph, 700, "middle"))
        b.append(text(250 + 6 * 40 + 20, y + 26, what, 13, t["ink2"], 500))
    return svg(W, H, "\n".join(b), t, f"{passed} of {total} checks pass on a fresh clone")


# 4. Steps -----------------------------------------------------------------------------
STEPS = [("0", "Start the platform", "Platform team"), ("1", "One URL, local models only", "Platform team"),
         ("2", "Different teams, different rights", "Team leads"), ("3", "Agent tools, controlled and counted", "Ops, app dev"),
         ("4", "Compliance: block, mask, check", "Compliance"), ("5", "Who used what, and what it cost", "Finance"),
         ("6", "From laptop to private platform", "Infra lead"), ("7", "Break it, watch the tests catch it", "Platform team")]


def wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + [cur]


def steps_fig(t):
    W, H = 1000, 240
    b = [arrow_defs(t)]
    n = len(STEPS)
    step = (W - 60) / n
    y = 70
    b.append(line(40, y, W - 40, y, t["rule"], sw=3))
    for i, (sid, title, owner) in enumerate(STEPS):
        cx = 30 + step * i + step / 2
        col = t["bad"] if sid == "7" else t["gateline"]
        b.append(f'<circle cx="{cx}" cy="{y}" r="20" fill="{t["card"]}" stroke="{col}" stroke-width="2.5"/>')
        b.append(text(cx, y + 6, sid, 16, col, 700, "middle"))
        for k, ln in enumerate(wrap(title, 15)):
            b.append(text(cx, y + 48 + k * 18, ln, 13, t["ink"], 600, "middle"))
        b.append(text(cx, y + 48 + 3 * 18 + 22, owner, 12, t["ink2"], 500, "middle"))
    b.append(text(40, 26, "The workshop: eight steps. Seven run live; step 6 is a plan.", 15, t["ink"], 700))
    return svg(W, H, "\n".join(b), t, "The eight workshop steps and who owns each")


def main():
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "--sync":
        sync(sys.argv[2])
        return
    logs = sorted((ROOT / "iac-workshop" / "results").glob("2026-12-14/gates-*.log"))
    for theme, t in THEMES.items():
        for name, content in (("before-after", before_after(t)), ("teams", teams(t)),
                              ("checks", checks(t, logs[-1])), ("steps", steps_fig(t))):
            (HERE / f"{name}-{theme}.svg").write_text(content)
            print("wrote", f"docs/figures/{name}-{theme}.svg")


if __name__ == "__main__":
    main()
