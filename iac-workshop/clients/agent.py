"""Ops-automation agent (R3). One key, one gateway URL, for both the model and the tools.

Loop: ask the gateway which tools this team may use (MCP), offer them to the model, run the tool calls
the model asks for (through the gateway again), and repeat until the model answers.
The agent never sees a model server, a tool server, or a provider key; the gateway decides and records.

Usage (inside the client container): python agent.py [TEAM_KEY_VAR] "question"
Exit code: 0 when the model gave a final answer; 1 when the gateway refused a model call, the model
returned no text, or the step limit was reached; 2 when the gateway refused with HTTP 429 because the
team's requests per minute are used up (one plain line, no traceback; MCP calls count against that limit check).
"""

import asyncio
import json
import sys

from common import GW, KEYS
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from openai import APIStatusError, OpenAI, RateLimitError

try:  # the HTTP client fastmcp uses; a response hook records each status, since the MCP client hides it
    import httpx2 as httpx
except ImportError:
    import httpx

key_var = sys.argv[1] if len(sys.argv) > 2 else "OPS_AUTOMATION_KEY"
question = sys.argv[-1] if len(sys.argv) > 1 else "Is payroll healthy? If not, what ticket covers it?"
KEY = KEYS[key_var]
llm = OpenAI(base_url=GW + "/v1", api_key=KEY)
statuses = []  # HTTP status of every MCP response, newest last


def rate_limited():
    print(f"[gateway] rate limit: {key_var}'s team has used its requests for this minute (HTTP 429); wait a minute and run again")
    return 2


async def _note(response):
    statuses.append(response.status_code)


def _mcp_client(**kwargs):
    return httpx.AsyncClient(**kwargs, event_hooks={"response": [_note]})


async def run():
    transport = StreamableHttpTransport(GW + "/mcp/", headers={"Authorization": f"Bearer {KEY}"},
                                        httpx_client_factory=_mcp_client)
    async with Client(transport) as mcp:
        tools = await mcp.list_tools()
        print(f"[gateway] models allowed for {key_var}: {allowed}; using {MODEL}")
        print(f"[gateway] tools allowed for {key_var}: {[t.name for t in tools]}")
        spec = [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                                  "parameters": getattr(t, "input_schema", None) or t.inputSchema}} for t in tools]
        msgs = [{"role": "system", "content": "You are ROIC's IT operations assistant. Use the tools. Answer in two sentences."},
                {"role": "user", "content": question}]
        retried = False

        def ask():
            nonlocal retried
            while True:
                r = llm.chat.completions.create(model=MODEL, messages=msgs, tools=spec, max_tokens=400)
                m = r.choices[0].message
                if retried or m.tool_calls or (m.content or "").strip():
                    return m
                retried = True   # the small CPU model sometimes returns nothing at all; ask once more, visibly
                print("[retry] the model returned no text and no tool call; asking once more")

        for step in range(5):
            try:
                m = ask()
            except RateLimitError:
                return rate_limited()
            except APIStatusError as e:  # e.g. a tool result carried an SSN back into the conversation
                err = (e.body or {}).get("error", e.body) if isinstance(e.body, dict) else e.body
                msg = err.get("message") if isinstance(err, dict) else str(err)
                print(f"[gateway] refused the next model call: HTTP {e.status_code}: {msg}")
                return 1
            if not m.tool_calls:
                if not (m.content or "").strip():
                    print("[no answer] the model returned no text")
                    return 1
                print(f"[answer] {m.content}")
                return 0
            msgs.append(m.model_dump(exclude_none=True))
            for tc in m.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                print(f"[tool call {step + 1}] {tc.function.name}({args})")
                seen = len(statuses)
                try:
                    res = await mcp.call_tool(tc.function.name, args)
                    out = json.dumps(res.structured_content or [c.text for c in res.content if hasattr(c, "text")])
                except Exception as e:  # a refused tool call comes back as an error the model can read
                    if 429 in statuses[seen:]:
                        return rate_limited()
                    out = json.dumps({"error": str(e)[:200]})
                print(f"[tool result] {out[:160]}")
                msgs.append({"role": "tool", "tool_call_id": tc.id, "content": out})
        print("[stopped] step limit reached")
        return 1


def main():
    global allowed, MODEL
    try:
        allowed = [m.id for m in llm.models.list().data]  # the gateway answers with this team's models only
    except RateLimitError:
        return rate_limited()
    MODEL = next((m for m in ("roic-reasoning", "roic-fast") if m in allowed), None)
    try:
        return asyncio.run(run())
    except Exception:
        if 429 in statuses:  # an MCP call (session open, list, call or close) was refused for the rate limit
            return rate_limited()
        raise


sys.exit(main())
