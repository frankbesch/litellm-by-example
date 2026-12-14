"""Create or update ROIC's three teams and one key per team (R2, R3). Safe to run again.

Each team gets: allowed models, a monthly budget, rate limits, and the internal tools it may call.
Rerunning updates the team settings and replaces each team's key (the old key is deleted).
Keys are written to clients/keys.env (git-ignored) and never printed.
Budgets and limits are workshop values, chosen so that limits are easy to trip live.
"""

import gw

TEAMS = {
    # team: models, monthly budget ($), requests/min, tokens/min, MCP servers
    "data-science": (["roic-reasoning", "roic-fast", "roic-embed", "roic-fast-openai"], 5.00, 60, 60000, ["roic_docs"]),
    "ops-automation": (["roic-reasoning", "roic-fast"], 2.00, 30, 30000, ["roic_docs", "roic_tickets", "roic_status"]),
    "app-dev": (["roic-fast", "roic-embed"], 1.00, 3, 20000, ["roic_docs"]),
}


def main():
    servers = gw.call("/v1/mcp/server")
    servers = servers if isinstance(servers, list) else servers.get("data", [])
    MCP = {s.get("server_name") or s.get("alias"): s["server_id"] for s in servers}

    existing = gw.teams_by_alias()
    lines = []
    for team, (models, budget, rpm, tpm, mcp) in TEAMS.items():
        perm = {"mcp_servers": [MCP[m] for m in mcp]}
        settings = {"team_alias": team, "models": models, "max_budget": budget, "budget_duration": "30d",
                    "rpm_limit": rpm, "tpm_limit": tpm, "object_permission": perm,
                    "metadata": {"cost_center": team, "owner": f"{team}-lead@roic.example"}}
        if team in existing:
            team_id = existing[team]["team_id"]
            gw.call("/team/update", {"team_id": team_id, **settings})
            action = "updated"
        else:
            team_id = gw.call("/team/new", settings)["team_id"]
            action = "created"
        gw.delete_keys([f"{team}-key"])
        k = gw.call("/key/generate", {"team_id": team_id, "key_alias": f"{team}-key", "models": models,
                                      "object_permission": perm, "metadata": {"team": team}})
        var = team.upper().replace("-", "_")
        lines += [(f"{var}_KEY", k["key"]), (f"{var}_TEAM_ID", team_id)]
        print(f"team {team} {action}: models={models} budget=${budget}/30d rpm={rpm} tools={mcp}")

    gw.write_env(gw.ROOT / "clients" / "keys.env", lines)
    print("keys written to clients/keys.env (values not shown)")


if __name__ == "__main__":
    main()
