"""Call one MCP tool through the gateway with a team's key. Usage: python tool_call.py KEY_VAR TOOL 'JSON args'"""
import asyncio
import json
import sys

from common import GW, KEYS
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

var, tool, args = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])


async def main():
    async with Client(StreamableHttpTransport(GW + "/mcp/", headers={"Authorization": f"Bearer {KEYS[var]}"})) as c:
        r = await c.call_tool(tool, args)
        print(f"[gateway] {var} called {tool}: {json.dumps(r.structured_content)[:120]}")

asyncio.run(main())
