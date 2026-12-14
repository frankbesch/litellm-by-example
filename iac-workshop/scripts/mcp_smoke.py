"""Readiness: call one internal tool through the gateway's MCP endpoint (admin key). Exit 1 if it does not work.
Plain JSON-RPC over streamable HTTP: initialize, then tools/call on roic_status.system_status."""

import json
import sys
import urllib.request

import gw

URL = gw.GW + "/roic_status/mcp"
HDR = {"Authorization": f"Bearer {gw.MK}", "Content-Type": "application/json",
       "Accept": "application/json, text/event-stream"}


def post(body, session=None):
    h = dict(HDR, **({"mcp-session-id": session} if session else {}))
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=h)
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read().decode()
        sid = r.headers.get("mcp-session-id")
    data = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")] or [raw]
    return json.loads(data[-1]), sid


try:
    _, sid = post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                   "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "ready", "version": "1"}}})
    res, _ = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                   "params": {"name": "system_status", "arguments": {"system": "erp"}}}, sid)
    text = json.dumps(res.get("result", res))
    ok = "operational" in text
    print(f"tool call through gateway: {'OK' if ok else 'FAILED'} ({text[:80]})")
    sys.exit(0 if ok else 1)
except Exception as e:
    print(f"tool call through gateway: FAILED ({type(e).__name__}: {str(e)[:100]})")
    sys.exit(1)
