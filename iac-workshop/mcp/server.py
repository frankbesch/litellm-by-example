"""Three mock internal tools for ROIC, served over MCP (streamable HTTP, port 8000, path /mcp).

Usage: python server.py docs|tickets|status
Synthetic data only (data.json). These stand in for an internal wiki search, a support-ticket
system, and a system-status page. They sit on an internal network; agents reach them only
through the LiteLLM gateway, which decides which team may call which tool and what it costs.
"""

import json
import sys
from pathlib import Path

from fastmcp import FastMCP

DATA = json.loads((Path(__file__).parent / "data.json").read_text())
kind = sys.argv[1] if len(sys.argv) > 1 else "docs"

if kind == "docs":
    mcp = FastMCP("roic-docs")

    @mcp.tool
    def search_docs(query: str) -> list[dict]:
        """Search ROIC's internal documentation. Returns matching pages with title and summary."""
        words = [w for w in query.lower().split() if len(w) > 2]
        hits = [d for d in DATA["docs"] if any(w in (d["title"] + " " + d["summary"]).lower() for w in words)]
        return hits[:3] or [{"title": "No match", "summary": f"No internal page matches '{query}'."}]

elif kind == "tickets":
    mcp = FastMCP("roic-tickets")

    @mcp.tool
    def get_ticket(ticket_id: str) -> dict:
        """Look up one support ticket by ID, for example INC-1042."""
        t = DATA["tickets"].get(ticket_id.upper())
        return t or {"error": f"ticket {ticket_id} not found"}

    @mcp.tool
    def list_open_tickets(system: str = "") -> list[dict]:
        """List open support tickets, optionally for one system (payroll, vpn, erp)."""
        return [
            {"id": k, **v}
            for k, v in DATA["tickets"].items()
            if v["state"] == "open" and (not system or v["system"] == system.lower())
        ]

elif kind == "status":
    mcp = FastMCP("roic-status")

    @mcp.tool
    def system_status(system: str) -> dict:
        """Current status of an internal system: payroll, vpn, or erp."""
        s = DATA["status"].get(system.lower())
        return s or {"error": f"unknown system {system}"}

else:
    sys.exit(f"unknown server kind: {kind}")

if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)
