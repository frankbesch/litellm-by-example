"""Break one control on purpose, then put it back (Step 7).

  python3 scripts/break_control.py grant    give app-dev the reasoning model (team AND key: both restrict access)
  python3 scripts/break_control.py revert   restore app-dev's models from the team table in scripts/seed.py

The keys are not replaced, so clients and Open WebUI keep working. `make test` should fail on exactly two
checks after `grant` (the refused call now succeeds; app-dev's profile no longer matches) and pass after `revert`.
"""

import sys

import gw
from seed import TEAMS

mode = sys.argv[1] if len(sys.argv) == 2 else ""
if mode not in ("grant", "revert"):
    sys.exit(__doc__)
keys = dict(l.split("=", 1) for l in (gw.ROOT / "clients" / "keys.env").read_text().splitlines() if "=" in l)
models = list(TEAMS["app-dev"][0])
if mode == "grant":
    models.append("roic-reasoning")
gw.call("/team/update", {"team_id": keys["APP_DEV_TEAM_ID"], "models": models})
gw.call("/key/update", {"key": keys["APP_DEV_KEY"], "models": models})
team = next(t for t in gw.call("/team/list") if t["team_id"] == keys["APP_DEV_TEAM_ID"])
info = gw.call("/key/info?key=" + keys["APP_DEV_KEY"])
key_models = (info.get("info") or info).get("models") or []
if sorted(team["models"]) != sorted(models) or sorted(key_models) != sorted(models):
    sys.exit(f"app-dev NOT in the intended state: team={sorted(team['models'])} key={sorted(key_models)}; rerun this command")
print(f"app-dev models now: {', '.join(sorted(team['models']))}"
      + ("   <- BROKEN on purpose: roic-reasoning granted" if "roic-reasoning" in team["models"] else "   <- baseline"))
