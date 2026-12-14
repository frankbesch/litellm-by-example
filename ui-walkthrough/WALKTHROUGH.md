# Admin UI walkthrough: the same six needs, by clicking

The [lab track](../iac-workshop/) builds ROIC's gateway with config files and scripts. This track does the same work in the LiteLLM Admin UI, so you can see where each control lives on screen. It uses the same running lab.

Written against LiteLLM v1.106.6 (open source). Menu names can move between versions.

## Before you start

1. In `../iac-workshop`: `make up`, then `make seed`. The UI is at http://127.0.0.1:4000/ui. Sign in as `admin`; `make logins SHOW=1` prints the password.
2. Optional: `python3 seed-traffic.py` sends real calls with each team's key, so the Usage and Teams screens have data. It takes a few minutes on CPU.
3. Before a second pass: `./lab-reset.sh` lists what the walkthrough created (dry run); `./lab-reset.sh --yes` deletes it.

Use a browser window wide enough to show the left menu; narrow windows hide it.

## The left menu

AI GATEWAY: Home · Virtual Keys · Playground · Models + Endpoints · Agentic › · MCP Servers · Skills · Guardrails · Policies · Tools ›
OBSERVABILITY: Usage · Model Leaderboard (Beta) · Cost Optimization · Logs · Lens (Beta) · Guardrails Monitor
ACCESS CONTROL: Teams · Internal Users · Organizations · Access Groups · Budgets
DEVELOPER TOOLS: API Reference · AI Hub · …

The search box at the top (⌘K) jumps to any page.

## Need 1: local and governed, one entry point

| Step | Path |
|---|---|
| See the models | Models + Endpoints → **Deployed Models**. Four rows: roic-reasoning, roic-fast, roic-embed, roic-fast-openai. Each shows its backend (`ollama_chat/…`, `openai/…`), "Defined in config", and the input and output price per 1M tokens. |
| Add a model | Models + Endpoints → **Add Model**. |
| Provider | Click the Provider box, type `ollama`, pick **Ollama Chat**, then click a blank area to close the list. Do not press Escape: it clears the provider. |
| Model name | Type `granite3.3:2b` (Ollama already has it; nothing downloads). Tab out. |
| Public name | Model Mappings fills itself with `granite3.3:2b`. Rename it to `roic-fast-ui`: this is the name teams call. |
| API Base | `http://ollama:11434`. The gateway runs in a container, and `ollama` is the service name, as in `config.yaml`. Leave API Key blank. |
| Pricing | Advanced Settings → **Custom Pricing** → Per Million Tokens → Input `0.10`, Output `0.40`. |
| Test, then save | **Test Connect**, then **Add Model**. The new row appears without "Defined in config". It survives restarts because the lab sets `STORE_MODEL_IN_DB=True`. |
| Call it | Playground → Chat → Virtual Key Source **Current UI Session** → model `roic-fast-ui` → send a prompt. |
| Check it | Logs → newest row: model, cost, duration, key. |

## Need 2: different internal consumers (team, then key)

| Step | Path |
|---|---|
| Read one team's contract | Teams → **ops-automation** → **Overview**. One screen shows the budget ($2.00, 30-day reset), TPM 30000 and RPM 30, models roic-reasoning and roic-fast, one service-account key, three MCP servers, and the global guardrails. |
| Compare | Teams → **app-dev**: $1.00, roic-fast and roic-embed, one MCP server (docs). |
| Create a team | Teams → **Create Team**: name `finance-pilot`, models `roic-fast`, max budget `1`, reset monthly, TPM `10000`, RPM `5`. Under MCP Settings → Allowed MCP Servers, pick `roic_docs`. Per-model budgets are an Enterprise feature and stay disabled. |
| Create a key in the team | Virtual Keys → **+ Create New Key**: Owned By **Service Account**, Team `finance-pilot`, key name `finance-pilot-key`. Leave Models empty to inherit the team's models. |
| See the hierarchy | Optional Settings shows the limit under each field: "Budget cannot exceed team max budget", and the same for TPM and RPM. |
| Key shown once | The secret appears once. Copy it for the next step. |
| Refused model | Playground → Virtual Key Source **Virtual Key** → paste the key → model `roic-reasoning` → send. The gateway refuses it. If the model list shows only the team's models, that list is the control. |

## Need 3: agentic tooling (MCP)

| Step | Path |
|---|---|
| Registered tools | **MCP Servers** → All Servers: roic_docs, roic_status, roic_tickets, each Healthy, HTTP, `http://mcp-*:8000/mcp`. |
| Tools per server | Click a server card: search_docs; get_ticket and list_open_tickets; system_status. |
| Who may call what | Teams → ops-automation shows three MCP servers; app-dev shows one. Grant more under the team's Settings tab. |
| Call a tool | Playground → Current UI Session → model **roic-reasoning** (the 2B model skips tools) → MCP Servers `roic_tickets` → "What is the status of ticket INC-1042?" |
| Accounted for | Usage → **MCP Server Activity**: each tool call has its own spend line. |

## Need 4: security and compliance

| Step | Path |
|---|---|
| The five controls | **Guardrails**: pii-block, pii-mask, response-check, injection-filter, tool-args-check. Provider LiteLLM Content Filter; modes pre_call, post_call and pre_mcp_call; all on by default. |
| Test without a model | Guardrails → **Test Playground** → pick pii-block and pii-mask → enter "Refund card 4111 1111 1111 1111 and email jane.doe@example.com" → **Test 2 guardrails**. pii-mask returns the email as `[EMAIL_REDACTED]`; pii-block returns "Content blocked: credit_card pattern detected". |
| Live request | Playground → roic-fast → send the email sentence (answered, masked), then the card sentence (blocked). |
| The record | Logs → open the newest row. The stored prompt shows `[EMAIL_REDACTED]`; blocked calls show Failure. |
| Optional: Presidio | The lab ships an optional `presidio-pii` guardrail, off by default. In the Playground, switch it on under Guardrails and send a sentence with a name and a city. The model receives `<PERSON>` and `<LOCATION>` in their place. |

## Need 5: tokenomics and accountability

| Step | Path |
|---|---|
| Spend at a glance | Home: spend, requests (succeeded and failed), tokens, average cost per request, latency. |
| By team | Usage → **Global Usage ▾** → **Team Usage** → Spend Per Team. |
| By key, model or tool | Usage tabs: Model Activity · Key Activity · MCP Server Activity · Endpoint Activity · **Export Data**. |
| By request tag | Usage → Tag Usage. |
| Budget against spend | Teams list → Spend / Budget column. |
| Per request | Logs: cost, team, key alias, model, tokens, user and tags for every call. |

## Need 6: enablement (do it again as code)

| Step | Path |
|---|---|
| The same call as code | Playground → **Get Code** (top right). |
| Every screen is an API | **API Reference** in the left menu. |
| The lab's script | `../iac-workshop/scripts/seed.py` calls `/team/new`, then `/key/generate` with the `team_id`: the same two steps as the Teams and Virtual Keys screens. |

## Tidy screens

A lab that has run `make test` many times collects test teams, keys and tags, and failed requests (429s, guardrail blocks, budget refusals) in Logs. For clean screens, run `make reset` in `../iac-workshop`, then `make up` and `make seed`.
