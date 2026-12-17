#!/usr/bin/env python3
"""Finance showback (R5): spend by team, model and MCP tool, from the gateway's own spend logs.

Every number comes from LiteLLM's spend log rows (Postgres, read through GET /spend/logs/v2).
Prices are the assumed internal rate card in litellm/config.yaml, not vendor or platform prices.

Usage:
  python3 scripts/showback.py                                   # showback: team x model/tool, then team vs budget
  python3 scripts/showback.py --since 2026-11-09T17:20:00Z      # reconcile a window against the rate card
  python3 scripts/showback.py --since 2026-11-09T17:20:00Z --key-alias ops-automation-key
  python3 scripts/showback.py --all                             # showback including run-/demo- test teams
  python3 scripts/showback.py --json                            # machine-readable (either mode)

Reconcile rules (one per row):
  model row     prompt_tokens x input price + completion_tokens x output price (config.yaml, by model_group)
  routed call   same, at the price of the model that answered (the row names a router, such as roic-auto)
  MCP tool call default_cost_per_query of the tool's MCP server (config.yaml)
  list_tools    not priced: 0
  failed call   not charged: 0
Exit codes: 0 all rows match, 1 at least one mismatch (reconcile mode), 2 gateway or config error.
"""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

ROOT = pathlib.Path(__file__).resolve().parent.parent
GW = os.environ.get("LITELLM_URL", "http://127.0.0.1:4000").rstrip("/")
CONFIG = ROOT / "litellm" / "config.yaml"
MCP_CALL_TYPES = ("call_mcp_tool", "list_mcp_tools")  # same set LiteLLM uses for MCP rows (litellm/types/utils.py)
TOLERANCE = Decimal("0.000000001")  # $1e-9: float rounding in the log, far below one token at any listed price
ZERO = Decimal(0)


# ---------- inputs ----------

def master_key():
    if os.environ.get("LITELLM_MASTER_KEY"):
        return os.environ["LITELLM_MASTER_KEY"]
    env = ROOT / ".env"
    for line in env.read_text().splitlines():
        if line.startswith("LITELLM_MASTER_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(f"error: LITELLM_MASTER_KEY not found in {env} or the environment")


def get(path, params=None):
    url = GW + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {master_key()}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError) as e:
        print(f"error: GET {path} failed: {e}", file=sys.stderr)
        sys.exit(2)


def load_rate_card(path=CONFIG):
    """Return ({name: (input_price, output_price)}, {mcp_server: cost_per_query}) as Decimals. A model is listed under its
    team-facing name (roic-fast) and under the name a routed row carries (ollama_chat/granite3.3:2b).
    Uses PyYAML when present; otherwise a minimal line parser for the keys this config uses."""
    text = path.read_text()
    models, servers = {}, {}
    try:
        import yaml  # noqa: PLC0415
    except ImportError:
        yaml = None
    if yaml is not None:
        doc = yaml.safe_load(text)
        for m in doc.get("model_list") or []:
            p = m.get("litellm_params") or {}
            models[m["model_name"]] = (Decimal(str(p.get("input_cost_per_token", 0))),
                                       Decimal(str(p.get("output_cost_per_token", 0))))
            models.setdefault(p.get("model"), models[m["model_name"]])
        for name, s in (doc.get("mcp_servers") or {}).items():
            cost = (((s or {}).get("mcp_info") or {}).get("mcp_server_cost_info") or {}).get("default_cost_per_query")
            if cost is not None:
                servers[name] = Decimal(str(cost))
        return models, servers, "PyYAML"
    section, model, server = None, None, None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        top = re.match(r"^([A-Za-z_]+):", line)
        if top:
            section = top.group(1)
            continue
        if section == "model_list":
            m = re.match(r"^\s*-\s*model_name:\s*(\S+)", line)
            if m:
                model = m.group(1)
                models[model] = [ZERO, ZERO]
                continue
            m = re.match(r"^\s*model:\s*(\S+)", line)
            if m and model:
                models.setdefault(m.group(1), models[model])    # the same list, so it gets the prices read below
                continue
            m = re.match(r"^\s*(input|output)_cost_per_token:\s*([0-9.eE+-]+)", line)
            if m and model:
                models[model][0 if m.group(1) == "input" else 1] = Decimal(m.group(2))
        elif section == "mcp_servers":
            m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
            if m:
                server = m.group(1)
                continue
            m = re.match(r"^\s*default_cost_per_query:\s*([0-9.eE+-]+)", line)
            if m and server:
                servers[server] = Decimal(m.group(1))
    return {k: tuple(v) for k, v in models.items()}, servers, "built-in parser, PyYAML not installed"


def parse_since(s):
    s = s.strip()
    if s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    # Python 3.10 fromisoformat needs a 3- or 6-digit fraction; pad or trim to 6.
    s = re.sub(r"\.(\d+)", lambda m: "." + (m.group(1) + "000000")[:6], s, count=1)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        raise SystemExit(f"error: --since must be ISO 8601, e.g. 2026-11-09T17:20:00Z (got {s!r})")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)  # a time without an offset is read as UTC
    return dt.astimezone(timezone.utc)


def row_time(r):
    return parse_since(r["startTime"])


def fetch_rows(start, end):
    """All spend log rows with start <= startTime <= end, via the paginated /spend/logs/v2 route.
    (/spend/logs with start_date/end_date returns a daily aggregate; /spend/logs/v2 returns rows.)"""
    fmt = "%Y-%m-%d %H:%M:%S"
    params = {"start_date": start.strftime(fmt), "end_date": end.strftime(fmt),
              "page_size": 1000, "sort_by": "startTime", "sort_order": "asc"}
    rows, page, capped = [], 1, False
    while True:
        d = get("/spend/logs/v2", {**params, "page": page})
        rows += d.get("data") or []
        capped = capped or bool(d.get("total_is_capped"))
        if page >= (d.get("total_pages") or 0):
            break
        page += 1
    return [r for r in rows if row_time(r) >= start], capped


# ---------- classify ----------

def dec(x):
    return ZERO if x is None else Decimal(repr(float(x)))


def describe(r):
    md = r.get("metadata") or {}
    cb = md.get("cost_breakdown") or {}
    # MCP rows carry model "MCP: <server>-<tool>" or "MCP: list_tools" and an empty model_group.
    is_tool = r.get("call_type") in MCP_CALL_TYPES or (r.get("model") or "").startswith("MCP:")
    if is_tool:
        # A call refused before routing (e.g. 403, tool not granted) is logged without a tool name.
        item = r.get("mcp_namespaced_tool_name") or (r.get("model") or "").replace("MCP: ", "", 1) or "(tool not logged)"
    else:
        item = r.get("model_group") or r.get("model") or "?"
    alias = md.get("user_api_key_alias")
    if not alias:
        alias = "(master key)" if r.get("api_key") == "litellm_proxy_master_key" else "(no key alias)"
    spend = dec(r.get("spend"))
    tool_usage = dec(cb.get("tool_usage_cost")) if not is_tool else spend
    return {
        "request_id": r.get("request_id"),
        "start_time": r.get("startTime"),
        "type": "tool" if is_tool else "model",
        "call_type": r.get("call_type"),
        "status": r.get("status") or "success",
        "team": md.get("user_api_key_team_alias") or r.get("team_id") or "(no team)",
        "team_id": r.get("team_id") or md.get("user_api_key_team_id") or "",
        "key_alias": alias,
        "key_hash": r.get("api_key") or "",
        "end_user": r.get("end_user") or "(API key only)",
        "item": item,
        "answered_by": r.get("model") or "",
        "prompt_tokens": int(r.get("prompt_tokens") or 0),
        "completion_tokens": int(r.get("completion_tokens") or 0),
        "model_cost": spend - tool_usage,
        "tool_cost": tool_usage,
        "spend": spend,
    }


def expected_cost(d, models, servers):
    """Recompute one row from the rate card. Returns (Decimal or None, rule text)."""
    if d["status"] == "failure":
        return ZERO, "failed call, not charged"
    if d["type"] == "tool":
        if d["call_type"] == "list_mcp_tools":
            return ZERO, "list_tools, not priced"
        server = d["item"].split("/", 1)[0]
        if server not in servers:
            return None, f"no default_cost_per_query for MCP server {server!r} in config.yaml"
        return servers[server], f"1 call x ${servers[server]:f} ({server} default_cost_per_query)"
    name = d["item"] if d["item"] in models else d["answered_by"]
    if name not in models:
        return None, f"no price for model {d['item']!r} in config.yaml"
    pin, pout = models[name]
    return (d["prompt_tokens"] * pin + d["completion_tokens"] * pout,
            (f"routed to {name}: " if name != d["item"] else "") +
            f"{d['prompt_tokens']} in x ${per_million(pin)}/M + {d['completion_tokens']} out x ${per_million(pout)}/M")


def per_million(price):
    return f"{(price * 1000000).normalize():f}"


def money(x, places=6):
    return f"{x:.{places}f}"


def jsonable(o):
    if isinstance(o, Decimal):
        return float(o)
    raise TypeError(type(o))


# ---------- mode 1: showback ----------

TEST_PREFIXES = ("run-", "demo-")


def demo_key_hashes():
    """Hashed tokens of team-less keys tagged metadata team 'finance-demo' (row.api_key is the hashed token)."""
    try:
        keys = get("/key/list", {"return_full_object": "true", "size": 100}).get("keys") or []
    except SystemExit:
        return set()
    return {k.get("token") for k in keys if k.get("token") and not k.get("team_id")
            and (k.get("metadata") or {}).get("team") == "finance-demo"}


def is_test_row(d, demo_hashes):
    if d["team_id"] or d["team"] not in ("(no team)",):
        return d["team"].startswith(TEST_PREFIXES)
    return d["key_alias"].startswith(TEST_PREFIXES) or d["key_hash"] in demo_hashes

def showback(args, models, servers, parser_name):
    end = datetime.now(timezone.utc) + timedelta(minutes=1)
    start = datetime(2000, 1, 1, tzinfo=timezone.utc)
    rows, capped = fetch_rows(start, end)
    rows = [describe(r) for r in rows]
    teams = get("/team/list")
    hidden = 0
    if not args.all:
        dh = demo_key_hashes()
        kept = [d for d in rows if not is_test_row(d, dh)]
        hidden = len(rows) - len(kept)
        rows = kept
        teams = [t for t in teams if not (t.get("team_alias") or "").startswith(TEST_PREFIXES)]

    groups = defaultdict(lambda: {"ok": 0, "failed": 0, "prompt_tokens": 0, "completion_tokens": 0,
                                  "model_cost": ZERO, "tool_cost": ZERO, "total": ZERO})
    team_logs = defaultdict(lambda: ZERO)
    users = defaultdict(lambda: {"calls": 0, "model_cost": ZERO, "tool_cost": ZERO, "total": ZERO})
    # Group by team ID, not alias: demo teams are deleted and recreated under the same alias each run.
    current = {t["team_id"]: (t.get("team_alias") or t["team_id"]) for t in teams}
    for d in rows:
        if d["team_id"] and d["team_id"] not in current:
            d["team"] = f"{d['team']} [deleted team {d['team_id'][:6]}]"
        g = groups[(d["team"], d["type"], d["item"])]
        g["failed" if d["status"] == "failure" else "ok"] += 1
        g["prompt_tokens"] += d["prompt_tokens"]
        g["completion_tokens"] += d["completion_tokens"]
        g["model_cost"] += d["model_cost"]
        g["tool_cost"] += d["tool_cost"]
        g["total"] += d["spend"]
        team_logs[d["team_id"] or d["team"]] += d["spend"]
        u = users[(d["team"], d["end_user"])]
        u["calls"] += 1
        u["model_cost"] += d["model_cost"]
        u["tool_cost"] += d["tool_cost"]
        u["total"] += d["spend"]

    team_rows = []
    for t in sorted(teams, key=lambda t: t.get("team_alias") or ""):
        alias = t.get("team_alias") or t["team_id"]
        counter, budget = dec(t.get("spend")), t.get("max_budget")
        logs = team_logs.get(t["team_id"], ZERO)
        team_rows.append({
            "team": alias, "logs_spend": logs, "team_spend_counter": counter,
            "max_budget": budget, "used": (float(counter) / budget) if budget else None,
            "counter_check": "MATCH" if abs(logs - counter) <= TOLERANCE else "DIFF",
        })
    no_team = {k: v for k, v in team_logs.items() if k not in current}

    lines = [(k, v) for k, v in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2]))]
    if args.json:
        print(json.dumps({
            "mode": "showback", "source": f"{GW}/spend/logs/v2", "rows_read": len(rows), "rows_capped": capped,
            "rate_card": str(CONFIG.relative_to(ROOT)), "lines": [
                {"team": k[0], "type": k[1], "item": k[2], **v} for k, v in lines],
            "teams": team_rows, "outside_teams": no_team,
            "end_users": [{"team": k[0], "end_user": k[1], **v} for k, v in sorted(users.items())],
            "hidden_rows": hidden, "test_teams_shown": bool(args.all),
        }, default=jsonable, indent=2))
        return 0

    print(f"ROIC AI showback. Source: LiteLLM spend logs ({len(rows)} rows, all time, read {end:%Y-%m-%d %H:%M} UTC).")
    print("Prices: assumed internal rate card in litellm/config.yaml, not vendor prices.")
    if capped:
        print("WARNING: the gateway capped the row count at 10,000; totals below are incomplete.")
    print()
    print("TYPE: model = a model call billed by tokens. tool = an MCP tool call billed per call.")
    hdr = f"{'TYPE':<6}{'TEAM':<16}{'MODEL OR MCP TOOL':<28}{'OK':>4}{'FAIL':>5}{'IN TOK':>8}{'OUT TOK':>8}" \
          f"{'MODEL $':>11}{'TOOL $':>11}{'TOTAL $':>11}"
    print(hdr)
    print("-" * len(hdr))
    for (team, typ, item), g in lines:
        print(f"{typ:<6}{team[:15]:<16}{item[:27]:<28}{g['ok']:>4}{g['failed']:>5}{g['prompt_tokens']:>8}"
              f"{g['completion_tokens']:>8}{money(g['model_cost']):>11}{money(g['tool_cost']):>11}"
              f"{money(g['total']):>11}")
    tm = sum((g["model_cost"] for g in groups.values()), ZERO)
    tt = sum((g["tool_cost"] for g in groups.values()), ZERO)
    print("-" * len(hdr))
    print(f"{'all':<6}{'':<16}{'':<28}{'':>4}{'':>5}{'':>8}{'':>8}{money(tm):>11}{money(tt):>11}{money(tm + tt):>11}")
    print()
    print("Spend by end user. END USER = the person Open WebUI forwards (end_user in the spend log).")
    hdr3 = f"{'TEAM':<16}{'END USER':<28}{'CALLS':>6}{'MODEL $':>11}{'TOOL $':>11}{'TOTAL $':>11}"
    print(hdr3)
    print("-" * len(hdr3))
    for (team, eu), u in sorted(users.items()):
        print(f"{team[:15]:<16}{eu[:27]:<28}{u['calls']:>6}{money(u['model_cost']):>11}{money(u['tool_cost']):>11}"
              f"{money(u['total']):>11}")
    print()
    print("Team totals against budget. LOGS $ = sum of the rows above; COUNTER $ = the team's spend in /team/list.")
    hdr2 = f"{'TEAM':<16}{'LOGS $':>11}{'COUNTER $':>11}{'BUDGET $':>10}{'USED':>8}  CHECK"
    print(hdr2)
    print("-" * len(hdr2))
    for t in team_rows:
        b = "-" if t["max_budget"] is None else f"{t['max_budget']:.2f}"
        u = "-" if t["used"] is None else f"{t['used']:.2%}"
        print(f"{t['team'][:15]:<16}{money(t['logs_spend']):>11}{money(t['team_spend_counter']):>11}{b:>10}{u:>8}"
              f"  {t['counter_check']}")
    for name, v in sorted(no_team.items()):
        print(f"{name[:15]:<16}{money(v):>11}{'-':>11}{'-':>10}{'-':>8}  (keys without a team: admin, budget demo)")
    if any(t["counter_check"] == "DIFF" for t in team_rows):
        print("\nDIFF: log rows and the team counter disagree (deleted log rows, a reset, or a spend write still queued).")
    if not args.all:
        print(f"\nhidden: {hidden} rows from test/demo teams (use --all to show)")
    return 0


# ---------- mode 2: reconcile ----------

def reconcile(args, models, servers, parser_name):
    start = parse_since(args.since)
    end = datetime.now(timezone.utc) + timedelta(minutes=1)
    rows, capped = fetch_rows(start, end)
    rows = [describe(r) for r in rows]
    if args.key_alias:
        rows = [d for d in rows if d["key_alias"] == args.key_alias]

    checked, bad = [], 0
    sum_exp, sum_rec = ZERO, ZERO
    for d in rows:
        exp, rule = expected_cost(d, models, servers)
        ok = exp is not None and abs(exp - d["spend"]) <= TOLERANCE
        bad += not ok
        sum_rec += d["spend"]
        sum_exp += exp if exp is not None else ZERO
        checked.append({**d, "recomputed": exp, "rule": rule, "result": "MATCH" if ok else "MISMATCH"})
    verdict = "MATCH" if bad == 0 and rows and not capped else ("MISMATCH" if bad else "NO ROWS" if not rows else "INCOMPLETE")

    if args.json:
        print(json.dumps({
            "mode": "reconcile", "since": start.isoformat(), "until": end.isoformat(), "key_alias": args.key_alias,
            "source": f"{GW}/spend/logs/v2", "rate_card": str(CONFIG.relative_to(ROOT)), "rate_card_parser": parser_name,
            "tolerance": TOLERANCE, "rows_capped": capped, "rows": checked,
            "recorded_total": sum_rec, "recomputed_total": sum_exp, "mismatches": bad, "verdict": verdict,
        }, default=jsonable, indent=2))
    else:
        who = f", key alias {args.key_alias}" if args.key_alias else ", all keys"
        print(f"Reconcile spend logs from {start:%Y-%m-%dT%H:%M:%SZ} to now{who}: {len(rows)} rows.")
        print(f"Rate card: litellm/config.yaml ({parser_name}). Tolerance ${TOLERANCE:f} per row.")
        if capped:
            print("WARNING: the gateway capped the row count at 10,000; the window is incomplete.")
        hdr = f"{'TIME (UTC)':<20}{'TYPE':<6}{'TEAM':<16}{'MODEL OR MCP TOOL':<28}{'STATUS':<8}" \
              f"{'RECOMPUTED $':>14}{'RECORDED $':>14}  RESULT    RULE"
        print(hdr)
        print("-" * len(hdr))
        for c in checked:
            rc = "n/a" if c["recomputed"] is None else f"{c['recomputed']:.10f}"
            print(f"{c['start_time'][:19]:<20}{c['type']:<6}{c['team'][:15]:<16}{c['item'][:27]:<28}"
                  f"{c['status'][:7]:<8}{rc:>14}{c['spend']:>14.10f}  {c['result']:<9} {c['rule']}")
        print("-" * len(hdr))
        print(f"Total recomputed ${sum_exp:.10f}  recorded ${sum_rec:.10f}  mismatched rows {bad}")
        print(f"{verdict}: {len(rows) - bad} of {len(rows)} rows match the rate card.")
    # Exit codes: 0 = every row matches and the window is complete; 1 = a mismatch; 2 = no rows or truncated window.
    return {"MATCH": 0, "MISMATCH": 1}.get(verdict, 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--since", help="ISO 8601 start of a window to reconcile (UTC if no offset), e.g. 2026-11-09T17:20:00Z")
    ap.add_argument("--key-alias", help="reconcile only rows from this key alias (needs --since)")
    ap.add_argument("--all", action="store_true", help="showback: include run-/demo- test teams (reconcile always includes all)")
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = ap.parse_args()
    if args.key_alias and not args.since:
        ap.error("--key-alias needs --since")
    models, servers, parser_name = load_rate_card()
    if not models:
        print(f"error: no model prices found in {CONFIG}", file=sys.stderr)
        return 2
    return (reconcile if args.since else showback)(args, models, servers, parser_name)


if __name__ == "__main__":
    sys.exit(main())
