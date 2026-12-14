#!/usr/bin/env python3
"""The lab's start page: roadmap, architecture, every command, and what is in the repo. One source, two outputs.

  python3 scripts/startpage.py --readme    rewrite the generated block in README.md from the data below
  python3 scripts/startpage.py --check     exit 1 if README.md's block differs from the data below

The workshop console serves the same page at http://127.0.0.1:4100/start (`make start` opens it), so the
README and the start page always say the same thing. Written for technologists who are new to AI, Docker or
cloud platforms: every command says what it does in plain words. Python standard library only.
"""
import html
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

INTRO = ("This lab runs a small company AI platform on one laptop: one gateway in front of local AI models and "
         "internal tools, three teams with different rights, safety filters, and the cost of every call. "
         "It needs no GPU and no cloud account.")

NEEDS = [("Machine", "macOS or Linux; Windows 11 through WSL2 (tested). No GPU."),
         ("Docker", "6 CPUs and 14 GB of memory for Docker (11 GB in light mode). On a Mac: brew install colima docker docker-compose, "
                    "then colima start --cpu 6 --memory 14. Docker Desktop: I tested it on Windows only (there, also switch on Settings, Resources, WSL integration for Ubuntu); on a Mac it is untested."),
         ("Get the code", "git clone https://github.com/frankbesch/litellm-by-example.git, then cd litellm-by-example/iac-workshop."),
         ("Disk", "About 10 GB free. Internet once, for the downloads."),
         ("Tools", "make, python3 3.10 or newer, curl, jq, openssl. make check tests all of this.")]

ROADMAP = [("Set up", "Check the machine, load the models, start the lab, create the teams.",
            "make check, make models, make up, make seed"),
           ("Prove it", "28 automatic checks run against the live lab.", "make test"),
           ("Walk the workshop", "Eight steps; each runs a real command and shows its proof.", "make console (or read LAB-GUIDE.md)"),
           ("Try it yourself", "Change a rule and watch the checks react.", "LAB-GUIDE.md, Exercises"),
           ("Take it to ROIC", "Onboard the first team, then plan the move to the private AI platform.",
            "docs/roic-playbook.html, docs/platform-landing.md")]

LIFECYCLE = [("Before you install", "make check", "Checks your tools, Docker's size, free disk and ports. Downloads nothing. Light mode: make check LITE=1."),
             ("Once", "make models", "Downloads the three local AI models, about 4.3 GB, into Docker."),
             ("Start", "make up", "Starts every service and waits until each one answers. If Docker has 11 GB rather than 14: make up LITE=1."),
             ("Create the teams", "make seed", "Creates the three teams and their keys."),
             ("Prove", "make test", "Runs 22 team checks and 6 audit checks (5 in light mode; the trace check is skipped). Ends in ALL CHECKS PASSED."),
             ("Sign in", "make logins", "Lists the admin web pages and their users. make logins SHOW=1 adds the passwords."),
             ("Something wrong?", "make doctor", "Names what is wrong and the one command that fixes it. Saves a report you can send."),
             ("Retry", "make down, then make up", "Restarts everything. Keeps your data. In light mode: make up LITE=1."),
             ("Start clean", "make reinstall", "Deletes the lab's data and keys, keeps the models, then starts, seeds and tests again, in the same mode. Asks first."),
             ("Pause", "make down", "Stops everything. Keeps the data and the models."),
             ("Remove everything", "make uninstall", "Removes the containers, data, models and images. Asks first.")]

INVENTORY = [("compose.yaml", "The lab's services and its private networks (Docker Compose)."),
             ("langfuse.yml", "Langfuse, the tracing service, and its storage."),
             ("litellm/config.yaml", "The gateway's rules: models, tools, prices and safety filters. Most changes happen here."),
             ("Makefile", "Every command on this page."),
             ("scripts/seed.py", "The three teams: their models, budgets, rate limits and tools."),
             ("clients/", "Code that plays a team's laptop: the checks (gates.py) and a tool-using agent (agent.py)."),
             ("mcp/", "Three small internal tool servers: docs, tickets and status."),
             ("scripts/", "Setup, the workshop console, cost by team (showback.py), doctor, and helpers."),
             ("docs/", "ROIC playbook, platform landing plan, cost method, limits, facilitator notes, diagrams."),
             ("results/", "Real run logs: green runs, deliberate red runs, and the x86 Linux evidence."),
             ("LAB-GUIDE.md", "The workshop, step by step, with exercises."),
             ("RESOURCES.md", "Learning log: what I read, what I got wrong first, and why I chose what I did.")]

TERMS = [("Gateway", "The one door every AI call goes through. Here it is LiteLLM; it checks who is calling and what they may use."),
         ("Container", "A packaged program that Docker runs in isolation. Each service in this lab is one."),
         ("Model", "The AI that writes answers. Three small open models run on your CPU."),
         ("Team key", "A password-like key per team. The gateway uses it to apply that team's rules."),
         ("Tool (MCP)", "An internal system an AI agent may call, like a ticket lookup. The gateway decides which team gets which."),
         ("Guardrail", "A filter that blocks or masks sensitive data, like a social security number, before a model sees it.")]

ARCH = ("Team machines sit on their own network: they cannot reach the models or the tool servers, only the gateway can. "
        "The models and the tool servers sit on two internal networks with no internet. Every call goes through the gateway, which applies the team's rules, "
        "records the cost, and sends a trace to Langfuse.")


def _table(head, rows):
    return ("| " + " | ".join(head) + " |\n|" + "---|" * len(head) + "\n" +
            "".join("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |\n" for r in rows))


def _how(c):
    """make commands and file paths as code; the words between them as text."""
    import re
    return re.sub(r"(make [a-z]+|[\w./-]+\.(?:md|pdf|html))", r"`\1`", c)


def markdown():
    out = ["## Start here", "",
           "`make start` opens this page in your browser, with the same content plus the diagram. It keeps running: leave it, and use a second terminal for the other commands. " + INTRO, "",
           "**Roadmap**", "",
           _table(["", "Stage", "What happens", "How"], [(str(i), a, b, _how(c)) for i, (a, b, c) in enumerate(ROADMAP, 1)]),
           "**Every command**", "",
           _table(["When", "Command", "What it does"], [(a, "`" + b.replace(", then ", "`, then `") + "`", c) for a, b, c in LIFECYCLE]),
           "**What you need**", "",
           _table(["", ""], NEEDS),
           "**What is in the repo**", "",
           _table(["Path", "What it is"], [("[" + p + "](" + p + ")", w) for p, w in INVENTORY]),
           "**Words used here**", "",
           _table(["Term", "In plain words"], TERMS)]
    return "\n".join(out).rstrip() + "\n"


BEGIN = "<!-- start-page: generated by python3 scripts/startpage.py --readme from scripts/startpage.py; do not edit by hand -->"
END = "<!-- /start-page -->"


def readme_block():
    return BEGIN + "\n" + markdown() + END


def write_readme(check=False):
    p = ROOT / "README.md"
    t = p.read_text()
    if BEGIN not in t or END not in t:
        sys.exit("README.md has no start-page markers")
    a, rest = t.split(BEGIN, 1)
    _, b = rest.split(END, 1)
    new = a + readme_block() + b
    if check:
        if new != t:
            print("README.md start page block is out of date: run python3 scripts/startpage.py --readme")
            return 1
        print("README.md start page block matches scripts/startpage.py")
        return 0
    p.write_text(new)
    print("README.md start page block written")
    return 0


def page():
    e = html.escape
    cmd = lambda c: "".join("<code>" + e(x) + "</code>" + (", then " if i < len(c.split(", then ")) - 1 else "")
                            for i, x in enumerate(c.split(", then ")))
    road = "".join(f'<li><span class="n">{i}</span><b>{e(a)}</b><p>{e(b)}</p><code>{e(c)}</code></li>'
                   for i, (a, b, c) in enumerate(ROADMAP, 1))
    life = "".join(f"<tr><td>{e(a)}</td><td>{cmd(b)}</td><td>{e(c)}</td></tr>" for a, b, c in LIFECYCLE)
    inv = "".join(f"<tr><td><code>{e(p)}</code></td><td>{e(w)}</td></tr>" for p, w in INVENTORY)
    needs = "".join(f"<div><b>{e(a)}</b>{e(b)}</div>" for a, b in NEEDS)
    terms = "".join(f"<div><b>{e(a)}</b>{e(b)}</div>" for a, b in TERMS)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ROIC LiteLLM lab: start page</title><style>
:root{{--paper:#F1F1F9;--card:#FBFBFE;--ink:#22232E;--ink2:#5C5F78;--rule:#D0D2E6;--brass:#A57C2C;--accent:#2E5F5A;color-scheme:light}}
@media(prefers-color-scheme:dark){{:root{{--paper:#12142A;--card:#1C203A;--ink:#E2E4F4;--ink2:#A3A8C6;--rule:#30365A;--brass:#CFA24E;--accent:#7DB5AE;color-scheme:dark}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 "Avenir Next",Inter,"Helvetica Neue",Arial,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:28px 20px 48px}}.tab{{width:56px;height:5px;background:var(--brass);margin-bottom:14px}}
.k{{font-size:13px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--ink2)}}h1{{font-size:34px;line-height:1.1;margin:6px 0 6px}}
.sub{{color:var(--ink2);max-width:72ch;margin:0 0 18px}}h2{{font-size:21px;margin:30px 0 10px}}code{{font-family:"IBM Plex Mono",Menlo,monospace;font-size:.9em}}
.go{{display:inline-block;margin:4px 0 8px;padding:10px 16px;border-radius:8px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600}}
ol.road{{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(5,1fr);gap:10px}}
ol.road li{{background:var(--card);border:1px solid var(--rule);border-top:5px solid var(--accent);padding:12px}}ol.road .n{{color:var(--accent);font-weight:700;font-size:20px;display:block}}
ol.road p{{margin:4px 0 8px;color:var(--ink2);font-size:14px}}ol.road code{{font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}}.grid div{{background:var(--card);border:1px solid var(--rule);padding:10px 12px;font-size:14px}}.grid b{{display:block}}
.tw{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--rule);font-size:15px}}
td,th{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--rule);vertical-align:top}}td:first-child{{white-space:nowrap;font-weight:600}}
.arch{{background:#fff;border:1px solid var(--rule);padding:10px;text-align:center}}.arch img{{max-width:100%;height:auto}}.cap{{color:var(--ink2);font-size:14px;max-width:80ch}}
@media(max-width:900px){{ol.road,.grid{{grid-template-columns:1fr 1fr}}td:first-child{{white-space:normal}}}}
@media(max-width:560px){{ol.road,.grid{{grid-template-columns:1fr}}h1{{font-size:27px}}}}
</style></head><body><main>
<div class="tab"></div><div class="k">ROIC LiteLLM lab · start page</div>
<h1>Run the lab on your laptop</h1><p class="sub">{e(INTRO)}</p>
<a class="go" href="/">Open the workshop console →</a><p class="cap">This page keeps running in its terminal. Use a second terminal for the commands below.</p>
<h2>Roadmap</h2><ol class="road">{road}</ol>
<h2>Architecture</h2><div class="arch"><img src="/files/lab-light.svg" alt="Lab architecture diagram"></div>
<p class="cap">{e(ARCH)} <a href="/files/lab.html" target="_blank" rel="noopener">Interactive version</a>.</p>
<h2>Every command</h2><div class="tw"><table><tr><th>When</th><th>Command</th><th>What it does</th></tr>{life}</table></div>
<h2>What you need</h2><div class="grid">{needs}</div>
<h2>What is in the repo</h2><div class="tw"><table><tr><th>Path</th><th>What it is</th></tr>{inv}</table></div>
<h2>Words used here</h2><div class="grid">{terms}</div>
<p class="cap" style="margin-top:22px">The same content is in README.md. Stuck? Run <code>make doctor</code> and send the report it saves under <code>results/doctor/</code>.</p>
</main></body></html>"""


if __name__ == "__main__":
    if sys.argv[1:] == ["--readme"]:
        sys.exit(write_readme())
    if sys.argv[1:] == ["--check"]:
        sys.exit(write_readme(check=True))
    sys.exit(__doc__)
