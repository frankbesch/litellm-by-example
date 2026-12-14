"""Fresh demo key for a live rate-limit beat, so the demo never touches a real team's key.

  python3 scripts/demo_keys.py rate    -> team demo-rate-team (2 requests/min) and key demo-rate-key

Deletes the previous demo team and key first, so every run starts at zero: 200, 200, then 429.
Writes DEMO_RATE_KEY to clients/demo-keys.env (git-ignored). Values are never printed.
"""

import sys
import time

import gw

if sys.argv[1:] != ["rate"]:
    sys.exit(__doc__)
gw.delete_keys(["demo-rate-key"])
old = gw.teams_by_alias().get("demo-rate-team")
if old:
    gw.call("/team/delete", {"team_ids": [old["team_id"]]})
team = gw.call("/team/new", {"team_alias": "demo-rate-team", "models": ["roic-fast"], "rpm_limit": 2,
                             "metadata": {"purpose": "live rate-limit demo", "created": time.strftime("%FT%T")}})
key = gw.call("/key/generate", {"key_alias": "demo-rate-key", "team_id": team["team_id"], "models": ["roic-fast"]})
gw.write_env(gw.ROOT / "clients" / "demo-keys.env", [("DEMO_RATE_KEY", key["key"])])
print("fresh demo team demo-rate-team: roic-fast only, 2 requests/min (key in clients/demo-keys.env, not shown)")
