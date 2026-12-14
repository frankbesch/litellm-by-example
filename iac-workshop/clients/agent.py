"""Ops-automation agent (R3). One key, one gateway URL, for both the model and the tools.

Loop: ask the gateway which tools this team may use (MCP), offer them to the model, run the tool calls
the model asks for (through the gateway again), and repeat until the model answers.
The agent never sees a model server, a tool server, or a provider key; the gateway decides and records.

Usage (inside the client container): python agent.py [TEAM_KEY_VAR] "question"
Exit code: 0 when the model gave a final answer; 1 when the gateway refused a model call, the model
returned no text, or the step limit was reached.
"""

import asyncio
import json
import sys

from common import GW, KEYS
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from openai import APIStatusError, OpenAI

key_var = sys.argv[1] if len(sys.argv) > 2 else "OPS_AUTOMATION_KEY"
question = sys.argv[-1] if len(sys.argv) > 1 else "Is payroll healthy? If not, what ticket covers it?"
KEY = KEYS[key_var]
llm = OpenAI(base_url=GW + "/v1", api_key=KEY)
allowed = [m.id for m in llm.models.list().data]  # the gateway answers with this team's models only
MODEL = next((m for m in ("roic-reasoning", "roic-fast") if m in allowed), None)


async def run():
    transport = StreamableHttpTransport(GW + "/mcp/", headers={"Authorization": f"Bearer {KEY}"})
    async with Client(transport) as mcp:
        tools = await mcp.list_tools()
        print(f"[gateway] models allowed for {key_var}: {allowed}; using {MODEL}")
        print(f"[gateway] tools allowed for {key_var}: {[t.name for t in tools]}")
        spec = [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                                  "parameters": getattr(t, "input_schema", None) or t.inputSchema}} for t in tools]
        msgs = [{"role": "system", "content": "You are ROIC's IT operations assistant. Use the tools. Answer in two sentences."},
                {"role": "user", "content": question}]
        for step in range(5):
            try:
                r = llm.chat.completions.create(model=MODEL, messages=msgs, tools=spec, max_tokens=400)
            except APIStatusError as e:  # e.g. a tool result carried an SSN back into the conversation
                err = (e.body or {}).get("error", e.body) if isinstance(e.body, dict) else e.body
                msg = err.get("message") if isinstance(err, dict) else str(err)
                print(f"[gateway] refused the next model call: HTTP {e.status_code}: {msg}")
                return 1
            m = r.choices[0].message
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
                try:
                    res = await mcp.call_tool(tc.function.name, args)
                    out = json.dumps(res.structured_content or [c.text for c in res.content if hasattr(c, "text")])
                except Exception as e:  # a refused tool call comes back as an error the model can read
                    out = json.dumps({"error": str(e)[:200]})
                print(f"[tool result] {out[:160]}")
                msgs.append({"role": "tool", "tool_call_id": tc.id, "content": out})
        print("[stopped] step limit reached")
        return 1


sys.exit(asyncio.run(run()))
