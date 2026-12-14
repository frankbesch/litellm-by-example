"""Fresh demo keys for one gate run, so every run shows a limit going from allowed to refused.

Creates (after deleting the previous run's):
  run-rate-team       a throwaway team with 2 requests/min, one key -> G2: 200, 200, then 429 (team limit)
  run-budget-key      key budget $0.00002           -> G5: 200, then refused
  run-team-budget     a throwaway team, budget $0.00002, with one key -> G5: team budget refused
Writes clients/run-keys.env with RUN_ID. Values are never printed.
"""

import sys
import time

import gw

run_id = sys.argv[1] if len(sys.argv) > 1 else time.strftime("run-%Y%m%d-%H%M%S")

gw.delete_keys(["run-rate-key", "run-budget-key", "run-team-budget-key"])
existing = gw.teams_by_alias()
old = [existing[a]["team_id"] for a in ("run-team-budget", "run-rate-team") if a in existing]
if old:
    gw.call("/team/delete", {"team_ids": old})

rate_team = gw.call("/team/new", {"team_alias": "run-rate-team", "models": ["roic-fast"], "rpm_limit": 2,
                                  "metadata": {"run": run_id}})
rate = gw.call("/key/generate", {"key_alias": "run-rate-key", "team_id": rate_team["team_id"], "models": ["roic-fast"],
                                 "metadata": {"run": run_id}})
budget = gw.call("/key/generate", {"key_alias": "run-budget-key", "models": ["roic-fast"], "max_budget": 0.00002,
                                   "metadata": {"team": "finance-demo", "run": run_id}})
team = gw.call("/team/new", {"team_alias": "run-team-budget", "models": ["roic-fast"], "max_budget": 0.00002,
                             "metadata": {"run": run_id}})
team_key = gw.call("/key/generate", {"key_alias": "run-team-budget-key", "team_id": team["team_id"],
                                     "models": ["roic-fast"], "metadata": {"run": run_id}})

gw.write_env(gw.ROOT / "clients" / "run-keys.env", [
    ("RUN_ID", run_id), ("RATE_KEY", rate["key"]), ("BUDGET_KEY", budget["key"]), ("TEAM_BUDGET_KEY", team_key["key"]),
])
print(f"run keys ready for {run_id} (values not shown)")
