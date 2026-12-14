# Run card: ROIC LiteLLM workshop

Generated from `scripts/steps.py` by `make run-card`. The workshop: 14 beats on the main path. Questions any time.

**Open:** By the end, ROIC's platform team can stand this up, prove every control with a test, and see the tests fail when we break a control on purpose.

| Step | Value | Beats: what the command does, then → what to watch |
|---|---|---|
| 0. Start the platform (One governed entry point ROIC controls · Platform team) | **Platform: LiteLLM gives ROIC one governed entry point for every AI call, and the same software runs on a private AI platform.** | Orientation (console "Start here"): the outcome → ROIC's three teams → gateway and LiteLLM → key → model name → agent and MCP → ▶ proof line → $GW, _KEY names → laptop vs platform table · 0a Gateway is up → watch the green line |
| 1. One URL, local models only (Inference stays on ROIC's machines, through one entry point · Platform team) | **Platform: with LiteLLM, models stay inside ROIC behind one URL, and the model behind a name can change without touching an app.** | 1b A call: who served it, what it cost → watch the green line (+ On the platform line) · 1c Bypass the gateway: not found by name → watch both lines · ✂ optional: 1a 1d |
| 2. Different teams, different rights (Data science, ops automation and app dev need different models, tools and limits · Team leads) | **Team leads: LiteLLM teams and virtual keys give each team its own models, budget and limits, set in one place.** | 2b A model it may not use: refused with 403 → watch the line that starts 'The requested model' · 2d Same model, a team that may use it ✱ → watch the line that starts with GATEWAY · ✂ optional: 2a 2c |
| 3. Agent tools, controlled and counted (Agents use internal tools, exposed and accounted for in one place · Ops automation, app dev) | **Ops and app dev: LiteLLM is also the MCP gateway, so agents get only the tools their key allows, and every tool call is priced.** | 3a Ops agent: tools granted by the gateway → watch the second line that starts with [gateway] (+ On the platform line) · 3c Call the ticket server anyway: refused → watch the second line · ✂ optional: 3b 3d |
| 4. Compliance: block, mask, check (Prevent or flag sensitive data in prompts, responses and tool calls · Compliance) | **Compliance: LiteLLM guardrails block or mask sensitive data before any model sees it, and the gateway keeps a record for audit.** | 4a A social security number: blocked at the gateway → watch the first line (+ On the platform line) · 4b An email is masked: what the model actually received → watch the line 'model saw' · 4c The filter's limit, shown honestly → watch the two codes · ✂ optional: 4d |
| 5. Who used what, and what it cost (Usage and cost by team, model and tool, with budgets · Finance) | **Finance: LiteLLM records the cost of every call by team, model and tool, so spend tracking comes built in.** | 5a Showback by team, model and tool ▣ → watch the ticket-tool row (+ On the platform line) · ✂ optional: 5b 5c |
| 6. From this laptop to a private AI platform (Land it on the platform · Infra lead) | **Platform: the same LiteLLM software runs on a Kubernetes-based private AI platform, so this pattern moves over; the table lists exactly what changes.** | 6a What changes on the platform → watch the green row |
| 7. Break it on purpose, watch the tests catch it (ROIC repeats this without help, and knows when it is broken · Platform team) | **Enablement: ROIC's own team proves every LiteLLM control with tests after each change, without us.** | 7a Grant app dev a forbidden model, then test ⚠ → watch for two FAIL lines, then CHECKS FAILED · 7b Put it back, test again ⚠ → watch the last line |

✱ your turn: the room picks · ⚠ changes the platform (7a breaks, 7b repairs) · ✂ optional, off the main path (→ skips it; click it in the map to run it) · ▣ switch to the Admin UI

**End:** the console shows the outcome again on 7b.

**If a beat fails:** press r (labeled RECORDED), move on. Never present a recorded run as live.
