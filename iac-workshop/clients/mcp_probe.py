"""Open one MCP tool server through the gateway with a team's key. Usage: python mcp_probe.py KEY_VAR SERVER"""
import json
import sys
import urllib.error
import urllib.request

from common import GW, KEYS

var, server = sys.argv[1], sys.argv[2]
body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "probe", "version": "1"}}}
req = urllib.request.Request(f"{GW}/{server}/mcp", data=json.dumps(body).encode(),
                             headers={"Authorization": f"Bearer {KEYS[var]}", "Content-Type": "application/json",
                                      "Accept": "application/json, text/event-stream"})
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        print(f"{var:<20} -> {server}: HTTP {r.status} allowed")
except urllib.error.HTTPError as e:
    try:
        d = json.loads(e.read().decode())
        msg = (d.get("error") or d.get("detail") or {})
        msg = (msg.get("message") or msg.get("error") or msg) if isinstance(msg, dict) else msg
    except ValueError:
        msg = ""
    print(f"{var:<20} -> {server}: HTTP {e.code} refused: {str(msg)[:90]}")
