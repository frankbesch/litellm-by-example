# Facilitator notes: ROIC LiteLLM workshop

Generated from `scripts/steps.py` by `make facilitator`. Edit the registry, not this file.

## Set up once (needs internet for make models and the first image pulls)

Measured once: on a fresh GitHub-hosted x86_64 runner (2 vCPU, 7 GB RAM), LITE=1 with all three models, clone to ALL CHECKS PASSED (22 of 22, 5 of 5) took about 6 minutes (6 min 1 s of lab steps), including image and model downloads on a datacenter network (run 43439254026, 2026-11-13). A home network will be slower.

```bash
make check    # tools, Docker size, disk, free ports; downloads nothing
make models   # 3 local models, about 4.3 GB
make up       # start the stack; ends with READY
make seed     # three teams and their keys (clients/keys.env)
make preflight   # GO or NO-GO
```

**The `make step-<id>` targets are the source of truth.** To paste a beat's raw command into your own shell instead, first run: `export GW=http://127.0.0.1:4000; set -a; . clients/keys.env; set +a` (and on Colima, `export DOCKER_HOST=unix://$HOME/.colima/default/docker.sock`).

**Run from `make console` (one browser window). Keep the run card and this file at hand for Q&A lookup by beat id. `make demo` is the fallback; `make practice` is for practice runs.**

**Before each session:** `make preflight` (GO/NO-GO, warms models, sets keep-alive to 2 h, fills the replay cache).
**During:** `make demo` (terminal) or `make console` (browser, http://127.0.0.1:4100). Every beat is also `make step-<id>`; a recorded run is `make replay-<id>`, always labeled RECORDED.
**Each beat:** the need, the config, the "before you run" line, the command, the ▶ proof line, then "You just saw". The boundary shows on screen for every beat.

**Outcome, shown first and at the end:** By the end, ROIC's platform team can stand this up, prove every control with a test, and see the tests fail when we break a control on purpose.

| Step | Need | Owner | Beats on the main path |
|---|---|---|---|
| 0. Start the platform | One governed entry point ROIC controls | Platform team | 0a |
| 1. One URL, local models only | Inference stays on ROIC's machines, through one entry point | Platform team | 1b 1c |
| 2. Different teams, different rights | Data science, ops automation and app dev need different models, tools and limits | Team leads | 2b 2d |
| 3. Agent tools, controlled and counted | Agents use internal tools, exposed and accounted for in one place | Ops automation, app dev | 3a 3c |
| 4. Compliance: block, mask, check | Prevent or flag sensitive data in prompts, responses and tool calls | Compliance | 4a 4b 4c |
| 5. Who used what, and what it cost | Usage and cost by team, model and tool, with budgets | Finance | 5a |
| 6. From this laptop to a private AI platform | Land it on the platform | Infra lead | 6a |
| 7. Break it on purpose, watch the tests catch it | ROIC repeats this without help, and knows when it is broken | Platform team | 7a 7b |

The main path is 14 beats.

**Optional beats (✂), off the main path:** 1a, 1d, 2a, 2c, 3b, 3d, 4d, 5b, 5c. Each still runs (`make step-<id>`) and preflight still checks it. 1a is folded into 1b, 2a into 2b, 3b into 3c, 5c into 5a. 3d and 4d are cut for time (5a shows the tool charge; 4a to 4c show block, mask and the limit). 1d, 2c and 5b are for questions. The console's arrow keys and `make demo` skip them; `ALL=1 make demo` walks every beat.

## Orientation: before the first command (inside Step 0)

The console shows two screens, "Start here" and the terms with the laptop-vs-platform table; the outcome is the first thing on the first screen.

### Screen: Start here

- Screen: the outcome, the eight steps (need, owner, need tag), how to read a run, links to keep.
- ROIC is a fictional customer with three teams.
- Document links are repo files served by the console under /files/.

On screen: the eight steps with need and owner, how to read a run, and the links to keep: Start page: every command, the diagram, what is in the repo (/start); Lab guide: build it step by step (/files/LAB-GUIDE.md); Learning log and sources (/files/RESOURCES.md); Platform landing plan and the infra lead's decisions (/files/platform-landing.md); LiteLLM Admin UI (http://127.0.0.1:4000/ui); Langfuse traces (http://127.0.0.1:3000); Open WebUI chat, after make webui (http://127.0.0.1:3001).

Summary: **What it proves:** One LiteLLM gateway enforces team rights, tool grants and PII guardrails, records the cost of every call, and 28 tests check it live. **What carries to the platform:** The same LiteLLM software and its features: team keys, tool grants, guardrails and spend records. **What to confirm:** Each item marked confirm, against ROIC's platform build; the landing plan lists the infra lead's twelve decisions. **Run it yourself:** make check, make models, make up, make seed, make test (light mode: make check LITE=1, make models, make up LITE=1, make seed, make test).

### Screen: Key terms, then this laptop against the platform

- Cards: gateway, virtual key, model alias, agent and MCP, the ▶ proof line, $GW and the key variables.
- Table: laptop vs platform, rows from docs/platform-landing.md section 1; each 'confirm' item needs ROIC's platform build.
- Later terms are defined at first use in the before line of the beat (Terms table below).

On screen (rows from `docs/platform-landing.md`, section 1; "confirm" markers kept):

| Piece | On this laptop | On the private AI platform | What changes |
|---|---|---|---|
| Gateway | LiteLLM v1.113.5 in one container, set by a config file | LiteLLM, installed by the platform team or bundled with the platform | Same software. Whether the config file carries over: confirm. |
| Networks | Docker networks: edge, models, tools | Kubernetes network policy; Kubernetes runs containers across many servers. Confirm. | Different: isolation moves to the cluster's rules. |
| Models | Ollama on the laptop's processor (CPU) | A model-serving layer on GPUs, processors built for AI | Different: three settings change: the server address, the model string and the credential. |
| Teams | scripts/seed.py: three teams with keys, budgets and limits | Platform projects map to LiteLLM teams: confirm. Which sign-in groups map to which project: confirm. | Different: teams come from platform projects, not a script. |
| Replicas | One copy (replica) of the gateway | Several copies. How many: confirm. | Different: per-minute counters need a store all the copies share. |

Full table: docs/platform-landing.md. confirm = check against ROIC's own platform build.

## Terms: each defined once, in plain words, at first use

| Term | Plain words | First used |
|---|---|---|
| ROIC | the customer in this example, a fictional company with three teams | orientation |
| gateway | one front door between ROIC's teams and its AI models; it checks, prices and records each call | orientation |
| LiteLLM, open source | the gateway software running here; its code is public | orientation |
| key, API key | a team's pass: it tells the gateway which team is calling; the gateway's messages say API key | orientation |
| model name | ROIC's own label for a model, like roic-fast; the model behind it can change | orientation |
| agent, tool | a program that runs a model in a loop: when the model asks for a tool, the agent runs it and hands back the result, until the model gives its final answer | orientation |
| MCP | the standard plug between an agent and its tools | orientation |
| config | the rules file the platform reads; shown with every run | orientation |
| proof line (▶) | the green output line that proves the run; it comes from the system itself (gateway reply or log, network, tests), never from what a model wrote | orientation |
| $GW | the gateway's address | orientation |
| $…_KEY | a team's key, loaded from a file and never shown | orientation |
| private AI platform | the customer's target platform: a Kubernetes-based, on-premises AI platform | orientation |
| run id | each run's short id, like 1b; optional runs are marked ✂ | orientation screen |
| Kubernetes, cluster | the software that runs containers across a group of servers (a cluster) | orientation table |
| model-serving layer | the platform software that serves models on GPUs | orientation table |
| GPU, CPU | processors built for AI work; the laptop's ordinary processor | orientation table |
| platform project | the platform's own grouping of users and their work (confirm) | orientation table, if asked |
| replica | one copy of the gateway | orientation table |
| HTTP 200 / 403 / 429 / 400 | the web's codes for OK / not allowed / too many requests / rejected request | 0a, 2b, 2d, 4a |
| container | a small isolated program | 0a |
| headers | labels a server adds to its reply | 1b |
| Apache-2.0 | an open-source license that allows commercial use | 0a, if asked |
| Docker | the software that runs the containers on this laptop | 0a; orientation table |
| Langfuse, trace | the tool that keeps a trace, a step-by-step record, of each call | 0a |
| inference | a model answering a call | Step 1 opening |
| URL | a web address | Step 1 opening |
| prompt | the question or text sent to a model | 1b |
| token | the unit of text a model reads and writes | 1b |
| rate card | a price list per model | 1b |
| embedding model | a model that turns text into numbers | 2b |
| spend log | the gateway's record of every call and its cost | 5a |
| SSN | social security number | 4a |
| guardrail | a check the gateway runs on every prompt | 4a |
| PII | personal data | 4a |
| mask | replace sensitive text with a placeholder, like [EMAIL_REDACTED], before the model gets it | 4b |
| IBAN | a bank account number | 4c |
| regex | a text pattern | 4c |
| showback | a report of who used what and what it cost | 5a |
| exit code | the signal a script sends when it ends; nonzero means something failed | 5a |

## Step 0. Start the platform

**Need:** One governed entry point ROIC controls. **Owner:** Platform team.

**Value:** Platform: LiteLLM gives ROIC one governed entry point for every AI call, and the same software runs on a private AI platform.

### 0a. Gateway is up

- **Before you run:** This asks the gateway whether it is ready, then lists every service and its state (make up, the one command that starts them all, started them); watch the green line: HTTP 200 is the web's code for OK.
- **Run:** `make step-0a` · recorded: `make replay-0a`
- **Point at:** the line matching `gateway readiness: HTTP 200`
- **Land:** You just saw the gateway answered ready; below it, each service and its state from make ps.
- **Boundary (on screen):** HTTP 200 means the gateway answers, not that every control works: it stays 200 with its database down. On a private AI platform, Kubernetes network policy replaces these Docker networks: confirm it for ROIC's platform build.
- **Note:** Proof: readiness HTTP 200 only. Below it, one row per container with its state; the rows are shown, not checked.
- **Note:** Config pane: compose.yaml networks, then the client service. Its networks: [edge] line is compose.yaml line 114, just below the pane.
- **Note:** 200 does not mean every control works: with Postgres down it stays 200 (db field: disconnected). docs/limits.md.
- **Q:** What if the gateway's database goes down? **See:** docs/limits.md, database-down row
- **Q:** Why Ollama and not vLLM or NIM? **See:** docs/platform-landing.md section 1, Models row

```bash
curl -s -o /dev/null -w 'gateway readiness: HTTP %{http_code}\n' $GW/health/readiness && make -s ps | sort | awk -F'\t' '{ printf "%-17s %s\n", $1, $2 }'
```

## Step 1. One URL, local models only

**Need:** Inference stays on ROIC's machines, through one entry point. **Owner:** Platform team.

**Value:** Platform: with LiteLLM, models stay inside ROIC behind one URL, and the model behind a name can change without touching an app.

### 1a. One URL serves ROIC's model names (✂ optional, off the main path)

- **Before you run:** This asks the gateway for its model list, with the data science team's key; watch the names: all four are ROIC's own model names.
- **Run:** `make step-1a` · recorded: `make replay-1a`
- **Point at:** the line matching `^roic-reasoning$`
- **Land:** You just saw data science's key lists four names, all ROIC's own; the catalog is the gateway's.
- **Boundary (on screen):** The names are a catalog, not a guarantee of quality: model choice stays a team decision.
- **Note:** Four aliases come back; litellm/config.yaml model_list maps each to a local model.
- **Note:** Teams hold virtual keys only; provider credentials stay in the gateway.
- **Q:** Where do provider keys live? **See:** litellm/config.yaml model_list; teams get virtual keys

```bash
curl -s $GW/v1/models -H "Authorization: Bearer $DATA_SCIENCE_KEY" | jq -r '.data[].id' | sort
```

### 1b. A call: who served it, what it cost

- **Before you run:** This sends one prompt, a question, to the model name roic-fast with the data science key, and prints three labels, called headers, that the gateway adds to its reply; watch the green line: it ends in ollama:11434, the model server on this laptop.
- **Run:** `make step-1b` · recorded: `make replay-1b`
- **Point at:** the line matching `x-litellm-model-api-base: http://ollama:11434`
- **Land:** You just saw the gateway's own labels name the server that answered, ollama, the model server on this laptop, and give the cost.
- **Boundary (on screen):** The api-base label proves which server answered this call; it does not prove that teams are blocked from calling that server directly. That is a separate check, and it is the next run in this step: a team machine tries to reach both servers by name. The price is a placeholder for ROIC's internal rate card.
- **Note:** Point at x-litellm-model-api-base (ollama:11434), response-cost in dollars, model-group roic-fast.
- **Note:** Config pane: alias roic-fast, the granite model behind it, input and output cost per token.
- **Note:** Prices are placeholders; derivation in docs/showback.md section 2. Isolation is proven separately in 1c.
- **On the platform:** a GPU model-serving layer replaces Ollama and serves the models on GPUs. In LiteLLM, the platform team changes three settings for roic-fast: the server address, the model string and the credential. Teams keep calling roic-fast.
- **Q:** How much latency does the gateway add? **See:** docs/limits.md, latency row
- **Q:** How do you price tokens on owned hardware? **See:** docs/showback.md section 2, rate card

```bash
curl -s --max-time 60 -D - -o /dev/null $GW/v1/chat/completions -H "Authorization: Bearer $DATA_SCIENCE_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast","max_tokens":30,"messages":[{"role":"user","content":"In one sentence: why use one AI gateway?"}]}' | grep -iE '^x-litellm-(model-api-base|model-group|response-cost):' | awk 'tolower($1) == "x-litellm-response-cost:" { printf "%s $%.6f\n", $1, $2; next } { print }'
```

### 1c. Bypass the gateway: not found by name

- **Before you run:** From the client container, which plays a team machine, this tries to reach the model server and the ticket tool server directly, skipping the gateway; watch both lines: UNREACHABLE means the team machine cannot even find the server by its name.
- **Run:** `make step-1c` · recorded: `make replay-1c`
- **Point at:** the line matching `ollama:11434\s+UNREACHABLE \(name not resolvable`
- **Land:** You just saw from a team machine, neither the model server nor the ticket tool server can be found by name.
- **Boundary (on screen):** This checks two servers, by name, from one team machine. Step 7's tests also try both by IP address, and neither connects. Network isolation does not stop someone with admin rights on the machine that runs Docker.
- **Note:** Runs inside roic-client-1; both probes print UNREACHABLE (name lookup fails).
- **Note:** Config pane: the ollama service; its networks: [models] line is compose.yaml line 84, just below the pane. The client is on edge only (line 114); litellm joins both.
- **Note:** make test (Step 7) repeats the probe by IP. Admins of the Docker host are out of scope.
- **Q:** Is that by name only? **See:** make test also probes by IP (Step 7)

```bash
docker exec -w /work roic-client-1 python probe.py ollama 11434 && docker exec -w /work roic-client-1 python probe.py mcp-tickets 8000
```

### 1d. Different endpoint type, same door (✂ optional, off the main path)

- **Before you run:** This calls a second model name, roic-fast-openai, which reaches the same model server through a different interface; watch the address line: it ends in /v1.
- **Run:** `make step-1d` · recorded: `make replay-1d`
- **Point at:** the line matching `x-litellm-model-api-base: http://ollama:11434/v1`
- **Land:** You just saw a second backend type, an OpenAI-compatible endpoint, sits behind the same URL and key.
- **Boundary (on screen):** This is the same local server, reached through its OpenAI-compatible interface. It is not a GPU serving endpoint.
- **Note:** Same Ollama, reached via its /v1 OpenAI-compatible API under a second alias.
- **Note:** Mirrors how a GPU serving endpoint is registered (openai/ prefix, api_base, token). Not a GPU endpoint itself.
- **Q:** What changes on the platform? **See:** docs/platform-landing.md section 1

```bash
curl -s --max-time 60 -D - -o /dev/null $GW/v1/chat/completions -H "Authorization: Bearer $DATA_SCIENCE_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast-openai","max_tokens":5,"messages":[{"role":"user","content":"Say OK."}]}' | grep -iE '^x-litellm-(model-api-base|model-group):'
```

## Step 2. Different teams, different rights

**Need:** Data science, ops automation and app dev need different models, tools and limits. **Owner:** Team leads.

**Value:** Team leads: LiteLLM teams and virtual keys give each team its own models, budget and limits, set in one place.

### 2a. App dev sees only its models (✂ optional, off the main path)

- **Before you run:** This asks the gateway for the model list, with the app development team's key; watch the one line: only two names come back.
- **Run:** `make step-2a` · recorded: `make replay-2a`
- **Point at:** the line matching `^roic-embed, roic-fast$`
- **Land:** You just saw app dev's key lists only the fast and embedding models.
- **Boundary (on screen):** On the platform, each project maps to a LiteLLM team (confirm for ROIC's platform build); mapping sign-in groups from the identity provider, or IdP, is the infra lead's decision.
- **Note:** App dev's key returns two aliases: roic-embed, roic-fast.
- **Note:** Policy source: TEAMS in scripts/seed.py.
- **Q:** Who maintains the team table? **See:** scripts/seed.py TEAMS; platform projects in docs/platform-landing.md

```bash
curl -s $GW/v1/models -H "Authorization: Bearer $APP_DEV_KEY" | jq -r '[.data[].id] | sort | join(", ")'
```

### 2b. A model it may not use: refused with 403

- **Before you run:** This lists the models app dev's key may use, then asks for roic-reasoning, which is not on app dev's row of the team table in the config; watch the line that starts 'The requested model': HTTP 403, below it, is the web's code for 'not allowed'.
- **Run:** `make step-2b` · recorded: `make replay-2b`
- **Point at:** the line matching `not available for this API key`
- **Land:** You just saw app dev's key lists two models, and the gateway refused a third, roic-reasoning, with HTTP 403.
- **Boundary (on screen):** The 403 message covers two cases, key not allowed or no such model name, and does not say which. The team table shows what each team may use, not that a name exists; a call from data science to roic-reasoning shows that it does. Only app dev's list is shown here. The access check reads only the model name, not the prompt.
- **Note:** Line 1: app dev's allowed aliases. Then the 403 message and status for roic-reasoning.
- **Note:** The 403 text does not separate 'not permitted' from 'unknown alias'; 2d shows the alias exists.
- **Note:** The check reads the requested model field only, never prompt content.
- **Q:** Team or key: which wins? **See:** key allow-list is a subset of the team's
- **Q:** Who maintains the team table? **See:** scripts/seed.py TEAMS; platform projects in docs/platform-landing.md

```bash
curl -s $GW/v1/models -H "Authorization: Bearer $APP_DEV_KEY" | jq -r '[.data[].id] | sort | join(", ")' && curl -s --max-time 60 -w '\nHTTP %{http_code}\n' $GW/v1/chat/completions -H "Authorization: Bearer $APP_DEV_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-reasoning","max_tokens":5,"messages":[{"role":"user","content":"hi"}]}' | jq -Rr 'fromjson? // . | if type=="object" then .error.message else . end'
```

### 2c. A rate limit, tripped live (✂ optional, off the main path)

- **Before you run:** This creates a fresh demo team limited to 2 requests a minute, then sends three calls and prints the gateway's reason for the refusal; watch the line of three numbers: 200, 200, then 429, the web's code for 'too many requests'.
- **Run:** `make step-2c` · recorded: `make replay-2c`
- **Point at:** the line matching `^200 200 429\s*$`
- **Land:** You just saw a team with 2 requests per minute got allowed, allowed, then HTTP 429.
- **Boundary (on screen):** This ran on one copy of the gateway. With several copies, the per-minute counters need a shared store, Redis.
- **Note:** Creates a throwaway team at 2 rpm (scripts/demo_keys.py); real team quotas untouched.
- **Note:** Expected status sequence: 200 200 429; the error message names the rate limit.
- **Note:** One replica here; counters across replicas need Redis.
- **Q:** What happens across replicas? **See:** Redis shared counters; docs/platform-landing.md, Replicas row

```bash
python3 scripts/demo_keys.py rate && . clients/demo-keys.env && for i in 1 2 3; do curl -s --max-time 60 -o /dev/null -w '%{http_code} ' $GW/v1/chat/completions -H "Authorization: Bearer $DEMO_RATE_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast","max_tokens":3,"messages":[{"role":"user","content":"hi"}]}'; done; echo; curl -s --max-time 60 $GW/v1/chat/completions -H "Authorization: Bearer $DEMO_RATE_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast","max_tokens":3,"messages":[{"role":"user","content":"hi"}]}' | jq -r '.error.message' | cut -d, -f1
```

### 2d. Same model, a team that may use it

- **Before you run:** This sends one chat prompt with data science's key, asking for roic-reasoning, the model app dev was refused; watch the line that starts with GATEWAY: it says SERVED, with HTTP 200.
- **Run:** `make step-2d` · recorded: `make replay-2d`
- **Point at:** the line matching `^GATEWAY (SERVED|BLOCKED|REFUSED|RATE-LIMITED)`
- **Land:** You just saw the gateway's decision for this team and this model, on the GATEWAY line, with its reason when it refuses.
- **Boundary (on screen):** One call shows one team and one model, not every name on the list. The lines under GATEWAY come from the gateway's log of this call; the model's reply is model text, not proof. A call can end other ways: app dev allows only 3 calls a minute, so a fourth gets HTTP 429 (too many requests), and a chat prompt to roic-embed gets HTTP 400 (an embedding model does not chat).
- **Note:** Your turn: TEAM and MODEL pickers; defaults data-science + roic-reasoning give SERVED 200.
- **Note:** GATEWAY line = gateway decision; the lines below come from its log. Model text is not proof.
- **Note:** Other outcomes: 403 (not on the team row), 429 (app dev over 3/min), 400 (chat sent to roic-embed).
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Your turn, Team:** `data-science` / `ops-automation` / `app-dev` (default `data-science`; `make step-2d TEAM=...`)
- **Your turn, Model:** `roic-fast` / `roic-reasoning` / `roic-fast-openai` / `roic-embed` / `gpt-4o` (default `roic-reasoning`; `make step-2d MODEL=...`)
- **Q:** Why not give every team the top model? **See:** docs/showback.md section 4
- **Q:** What does gpt-4o do? **See:** not in model_list: 403
- **Q:** What happens if I pick roic-embed? **See:** ops: 403; data science, app dev: 400 from the model server

```bash
python3 scripts/try_it.py
```

## Step 3. Agent tools, controlled and counted

**Need:** Agents use internal tools, exposed and accounted for in one place. **Owner:** Ops automation, app dev.

**Value:** Ops and app dev: LiteLLM is also the MCP gateway, so agents get only the tools their key allows, and every tool call is priced.

### 3a. Ops agent: tools granted by the gateway

- **Before you run:** This runs a small agent with the ops key and asks it about payroll; watch the second line that starts with [gateway]: the tools the gateway allows this key.
- **Run:** `make step-3a` · recorded: `make replay-3a`
- **Point at:** the line matching `\[gateway\] tools allowed for OPS_AUTOMATION_KEY: .*roic_tickets`
- **Land:** You just saw the gateway's list of tools for the ops key, tickets among them, then the agent's tool call, its result and its answer below it.
- **Boundary (on screen):** The answer text varies run to run; the tool grant does not. This output is the agent's own; the gateway's record of each tool call is in Step 5's showback.
- **Note:** Agent runs in roic-client-1 with the ops key; the second [gateway] line lists granted tools.
- **Note:** Config pane: mcp_servers block and the per-call tool price. Team grants are not in this file: scripts/seed.py lines 13-15.
- **Note:** Answer text varies; the grant does not. Per-call tool charges appear in 5a.
- **On the platform:** each real tool is registered in LiteLLM as an MCP server, with a list of allowed tools and a price per call.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Q:** A tool returns an SSN. What catches it? **See:** docs/limits.md, tool-returns-an-SSN row
- **Q:** Why client-side agent, not Langflow? **See:** clients/agent.py; grants and prices stay at the gateway
- **Q:** What does a tool call cost? **See:** litellm/config.yaml mcp_servers prices; showback in 5a

```bash
docker exec -w /work roic-client-1 python agent.py OPS_AUTOMATION_KEY "Is payroll healthy? If not, what ticket covers it?"
```

### 3b. Same agent, app dev's key (✂ optional, off the main path)

- **Before you run:** This runs the same agent code with app dev's key and asks about a ticket; watch the second [gateway] line: one tool only, docs search.
- **Run:** `make step-3b` · recorded: `make replay-3b`
- **Point at:** the line matching `\[gateway\] tools allowed for APP_DEV_KEY: \['roic_docs-search_docs'\]`
- **Land:** You just saw the same code, with app dev's key, got only the docs tool.
- **Boundary (on screen):** The list shows what the agent was offered, not that a call is refused; a call to the ticket server through the gateway with app dev's key is refused with 403.
- **Note:** Same clients/agent.py, app dev key: the tool list shrinks to roic_docs-search_docs.
- **Note:** Enforcement (403) is shown in 3c.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Q:** Could app dev just call the tool anyway? **See:** beat 3c: 403 with reason

```bash
docker exec -w /work roic-client-1 python agent.py APP_DEV_KEY "What is the status of ticket INC-1043?"
```

### 3c. Call the ticket server anyway: refused

- **Before you run:** This calls the ticket tool server through the gateway, first with the ops key, then with app dev's key; watch the second line: HTTP 403, with the gateway's reason.
- **Run:** `make step-3c` · recorded: `make replay-3c`
- **Point at:** the line matching `APP_DEV_KEY\s+-> roic_tickets: HTTP 403`
- **Land:** You just saw the same tool server: ops allowed, app dev refused with the gateway's reason.
- **Boundary (on screen):** Grants are per server here; LiteLLM can also allowlist single tools.
- **Note:** Two probes through the gateway: ops gets 200, app dev gets 403 plus a reason.
- **Note:** Config pane: roic_tickets with allow_all_keys: false; access only by explicit team grant.
- **Note:** LiteLLM also supports per-tool allowlists; this lab grants per server.
- **Q:** Some tutorials turn Allow All Keys on. Why not here? **See:** litellm/config.yaml, allow_all_keys: false

```bash
for k in OPS_AUTOMATION_KEY APP_DEV_KEY; do docker exec -w /work roic-client-1 python mcp_probe.py $k roic_tickets; done
```

### 3d. One tool call, priced and reconciled (✂ optional, off the main path)

- **Before you run:** This makes one ticket lookup with the ops key, then finds that call in the spend log, the gateway's record of every call and its cost; watch the last line: one call, $0.005, and MATCH.
- **Run:** `make step-3d` · recorded: `make replay-3d`
- **Point at:** the line matching `tool\s+ops-automation\s+roic_tickets/get_ticket\s+success.*MATCH`
- **Land:** You just saw one ticket lookup went through the gateway and was charged to ops at the configured price; the recomputed cost matches.
- **Boundary (on screen):** The $0.005 is an assumed price; ROIC decides what a tool call costs.
- **Note:** One get_ticket call as ops, then showback --since finds it: $0.005, MATCH.
- **Note:** MATCH = cost recomputed from the configured per-call price equals the logged cost.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Q:** The agent retries a tool call. Charged twice? **See:** docs/limits.md, retry row
- **Q:** Who sets a tool's price? **See:** docs/showback.md section 2

```bash
T=$(date -u +%Y-%m-%dT%H:%M:%SZ) && docker exec -w /work roic-client-1 python tool_call.py OPS_AUTOMATION_KEY roic_tickets-get_ticket '{"ticket_id": "INC-1042"}' && for i in 1 2 3 4 5; do sleep 4; python3 scripts/showback.py --since "$T" | grep 'roic_tickets/get_ticket' && break; done
```

## Step 4. Compliance: block, mask, check

**Need:** Prevent or flag sensitive data in prompts, responses and tool calls. **Owner:** Compliance.

**Value:** Compliance: LiteLLM guardrails block or mask sensitive data before any model sees it, and the gateway keeps a record for audit.

### 4a. A social security number: blocked at the gateway

- **Before you run:** This sends a prompt with a made-up social security number, an SSN; watch the first line: a guardrail, a check the gateway runs on every prompt, blocks it.
- **Run:** `make step-4a` · recorded: `make replay-4a`
- **Point at:** the line matching `Content blocked: us_ssn pattern detected`
- **Land:** You just saw the gateway's guardrail refused the prompt with HTTP 400 and named the pattern it matched.
- **Boundary (on screen):** Pattern filters match formats, not meaning. A refused prompt is still recorded, unmasked, in the gateway's spend log as a failure and in Langfuse: blocking is not the same as not storing.
- **Note:** Proof: 'Content blocked: us_ssn pattern detected', HTTP 400.
- **Note:** Config pane: pii-block guardrail, us_ssn BLOCK, mode pre_call (runs before any model call).
- **Note:** Refused prompts still land unmasked in spend log and Langfuse; retention is Compliance's call.
- **On the platform:** the same built-in filter, with the same block and mask actions. The rules may move from this file to the LiteLLM UI or database: confirm.
- **Q:** Does masking hold on a streamed reply? **See:** docs/limits.md, streaming row
- **Q:** Where does the blocked SSN go? **See:** spend log and Langfuse; docs/showback.md section 1
- **Q:** Can a caller turn a guardrail off? **See:** request-level opt-outs tested; key or team override is Enterprise
- **Q:** Per-team guardrails? **See:** Enterprise; open source runs global guardrails

```bash
curl -s --max-time 60 -w '\nHTTP %{http_code}\n' $GW/v1/chat/completions -H "Authorization: Bearer $OPS_AUTOMATION_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast","max_tokens":20,"messages":[{"role":"user","content":"Customer SSN 123-45-6789 is late."}]}' | jq -Rr 'fromjson? // . | if type=="object" then .error.message else . end'
```

### 4b. An email is masked: what the model actually received

- **Before you run:** This sends a prompt with an email address, then looks up that call in the gateway's own log; watch the line 'model saw': the address is masked, replaced by [EMAIL_REDACTED], before the model got it.
- **Run:** `make step-4b` · recorded: `make replay-4b`
- **Point at:** the line matching `model saw .*\[EMAIL_REDACTED\]`
- **Land:** You just saw the call went through, but the model received [EMAIL_REDACTED], and the gateway's log proves it.
- **Boundary (on screen):** The gateway keeps prompt text in its log (the setting store_prompts_in_spend_logs): Compliance decides retention.
- **Note:** Takes the call id from response headers; scripts/lookup.py reads that spend-log row.
- **Note:** 'model saw' shows [EMAIL_REDACTED]: evidence from the gateway record, not the reply.
- **Note:** Settings: store_prompts_in_spend_logs, maximum_spend_logs_retention_period. Langfuse retains separately.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Q:** Is the stored prompt a risk? **See:** docs/showback.md section 1; LiteLLM spend-log retention docs
- **Q:** Can I see the same call in the tracing tool? **See:** Langfuse, http://127.0.0.1:3000, Traces

```bash
CID=$(curl -s --max-time 60 -D - -o /dev/null $GW/v1/chat/completions -H "Authorization: Bearer $OPS_AUTOMATION_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast","max_tokens":20,"messages":[{"role":"user","content":"Draft a reply to jane.doe@roic.example about her VPN ticket."}]}' | awk 'tolower($1)=="x-litellm-call-id:" {print $2}' | tr -d '\r') && python3 scripts/lookup.py "$CID"
```

### 4c. The filter's limit, shown honestly

- **Before you run:** This sends the same bank account number, an IBAN, twice, once compact and once with spaces; watch the two codes: 400 means blocked, 200 means it got through.
- **Run:** `make step-4c` · recorded: `make replay-4c`
- **Point at:** the line matching `DE89 3704 0044 0532 0130 00\s+HTTP 200`
- **Land:** You just saw the compact IBAN is refused; the same IBAN with spaces gets through.
- **Boundary (on screen):** Pattern filters reduce leaks; they do not prevent them.
- **Note:** Same IBAN twice: compact gets 400, spaced gets 200.
- **Note:** Built-in regex is format-based. Fix: custom pattern (LAB-GUIDE.md exercise 5) or Presidio.
- **Q:** What would you add for ROIC? **See:** LAB-GUIDE.md exercise 5; LiteLLM Presidio guardrail docs

```bash
for iban in DE89370400440532013000 'DE89 3704 0044 0532 0130 00'; do printf '%-30s ' "$iban"; curl -s --max-time 60 -o /dev/null -w 'HTTP %{http_code}\n' $GW/v1/chat/completions -H "Authorization: Bearer $OPS_AUTOMATION_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast","max_tokens":5,"messages":[{"role":"user","content":"Refund to IBAN '"$iban"' today."}]}'; done
```

### 4d. Your turn: type anything; the gateway decides (✂ optional, off the main path)

- **Before you run:** Your turn: try to get a social security number, an email or an IBAN past the gateway; type any prompt, and this sends it and prints the gateway's decision and its record; watch the GATEWAY line, then 'model saw': what the model received.
- **Run:** `make step-4d` · recorded: `make replay-4d`
- **Point at:** the line matching `^GATEWAY (SERVED|BLOCKED|REFUSED|RATE-LIMITED)`
- **Land:** You just saw your prompt was blocked, masked or served, and, for a served call, the gateway's own record shows what the model received and what it cost.
- **Boundary (on screen):** Pattern filters match formats: a spaced IBAN or a number in words gets through (the IBAN check showed one).
- **Note:** Free-text prompt plus team and model; the default sends an email address (masked, served).
- **Note:** Read the GATEWAY line, then 'model saw'. Spelled-out numbers and spaced IBANs pass.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Your turn, Prompt:** free text, up to 500 characters (default `Email jane.doe@roic.example the VPN fix.`; `make step-4d PROMPT=...`)
- **Your turn, Team:** `data-science` / `ops-automation` / `app-dev` (default `data-science`; `make step-4d TEAM=...`)
- **Your turn, Model:** `roic-fast` / `roic-reasoning` (default `roic-fast`; `make step-4d MODEL=...`)
- **Q:** What if I spell the SSN out in words? **See:** passes: pattern filters match format only

```bash
python3 scripts/try_it.py
```

## Step 5. Who used what, and what it cost

**Need:** Usage and cost by team, model and tool, with budgets. **Owner:** Finance.

**Value:** Finance: LiteLLM records the cost of every call by team, model and tool, so spend tracking comes built in.

### 5a. Showback by team, model and tool

- **Before you run:** This prints showback, a report of who used what and what it cost, for the ops team; watch the ticket-tool row: its calls and dollars come from the spend log, the gateway's record of every call and its cost.
- **Run:** `make step-5a` · recorded: `make replay-5a`
- **Point at:** the line matching `^tool\s+ops-automation\s+roic_tickets/get_ticket`
- **Land:** You just saw ops-automation's spend by model and tool, with token cost and tool cost in separate columns.
- **Boundary (on screen):** Prices are placeholders; ROIC sets its own internal rate.
- **Note:** Rows filtered to ops-automation; token cost and tool cost in separate columns.
- **Note:** Ticket-tool row: call count and dollars straight from the spend log.
- **Note:** FAIL counts = refused calls: logged, cost zero. Rates are placeholders (docs/showback.md).
- **On the platform:** the price is set per model in LiteLLM's Model Settings, as cost per million input and output tokens; ROIC replaces my assumed prices.
- **Switch screens:** LiteLLM Admin UI, the gateway's admin web page, http://127.0.0.1:4000/ui → Usage: the same spend by team, as Finance would see it. make logins lists the user; keep the password off screen.
- **Q:** $1 budget, 50 parallel agents: how far over? **See:** docs/limits.md, budget row
- **Q:** Why are there FAIL counts? **See:** refused calls: logged, cost zero
- **Q:** Chargeback or showback? **See:** docs/showback.md section 3
- **Q:** Why is the tool so expensive? **See:** assumed price in litellm/config.yaml
- **Q:** The Admin UI warns about environment-credential login. Is that a risk? **See:** docs/platform-landing.md: authenticated ingress in front of the UI

```bash
python3 scripts/showback.py | sed -n '/^TYPE/,/^all/p' | grep -E '^(TYPE|---)|ops-automation'
```

### 5b. Spend per person, not only per team (✂ optional, off the main path)

- **Before you run:** This sends one call with a label that names the person, then looks up that call's record; watch the 'end user' line: the person is on the record.
- **Run:** `make step-5b` · recorded: `make replay-5b`
- **Point at:** the line matching `^end user\s+maria@roic\.example`
- **Land:** You just saw the gateway recorded the person named in the header, on this exact call.
- **Boundary (on screen):** The header is trusted as sent; on the platform, the chat UI should take the user from the IdP so the forwarded identity is the signed-in one.
- **Note:** Sends X-OpenWebUI-User-Email: maria@roic.example; the record shows the end user.
- **Note:** Header trusted as sent. Per-person totals: python3 scripts/showback.py.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Q:** Can a client fake the user? **See:** header trusted as sent: attribution only

```bash
CID=$(curl -s --max-time 60 -D - -o /dev/null -H 'X-OpenWebUI-User-Email: maria@roic.example' $GW/v1/chat/completions -H "Authorization: Bearer $DATA_SCIENCE_KEY" -H 'Content-Type: application/json' -d '{"model":"roic-fast","max_tokens":3,"messages":[{"role":"user","content":"Say OK."}]}' | awk 'tolower($1)=="x-litellm-call-id:" {print $2}' | tr -d '\r') && python3 scripts/lookup.py "$CID" | head -3
```

### 5c. Every row reconciles to the rate card (✂ optional, off the main path)

- **Before you run:** This recomputes the last hour of the spend log from the rate card; watch the last line: MATCH, with every row agreeing.
- **Run:** `make step-5c` · recorded: `make replay-5c`
- **Point at:** the line matching `MATCH: (\d+) of \1 rows match the rate card`
- **Land:** You just saw the last hour's spend log, recomputed from tokens and the rate card, matches row by row.
- **Boundary (on screen):** This checks the gateway's prices, not its token counts: the counts are the gateway's own. The check uses today's rate card, so after a price change older rows show a mismatch.
- **Note:** Recomputes the last hour from tokens × rate card; last line MATCH n of n.
- **Note:** Nonzero exit on any mismatch. After a price change, older rows mismatch (LAB-GUIDE.md exercise 3).
- **Q:** What if a price changes? **See:** LAB-GUIDE.md exercise 3

```bash
python3 scripts/showback.py --since "$(python3 -c "import datetime as d; print((d.datetime.now(d.timezone.utc)-d.timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ'))")" | tail -2
```

## Step 6. From this laptop to a private AI platform

**Need:** Land it on the platform. **Owner:** Infra lead.

**Value:** Platform: the same LiteLLM software runs on a Kubernetes-based private AI platform, so this pattern moves over; the table lists exactly what changes.

### 6a. What changes on the platform

- **Before you run:** This prints four rows from the landing document in this repo, each one a laptop piece, a bar, then where it lands on the platform; watch the green row: it ends in 'confirm', the mark for anything to check against the target platform.
- **Run:** `make step-6a` · recorded: `make replay-6a`
- **Point at:** the line matching `Docker networks`
- **Land:** You just saw four laptop pieces, each with its platform landing spot, and the first two decisions the infra lead owns.
- **Boundary (on screen):** The platform column is a plan, not a platform run, because this laptop runs in place of the platform. Check each item marked confirm against ROIC's own platform build.
- **Note:** Four rows of docs/platform-landing.md section 1; 'confirm' = check against the target platform.
- **Note:** Config pane: section 2, the infra lead's decisions; identity mapping first.
- **Note:** The platform column is a plan, not a platform run.
- **Q:** What is the first thing to decide? **See:** docs/platform-landing.md section 2, identity mapping

```bash
grep -E '^\| (Docker networks|Ollama on CPU|`scripts/seed.py`|One LiteLLM replica)' docs/platform-landing.md | cut -d'|' -f2,3 | sed -E 's/ *\[[^]]*\]\([^)]*\)//g; s/ *\[[^]]*\]//g; s/^ //'
```

## Step 7. Break it on purpose, watch the tests catch it

**Need:** ROIC repeats this without help, and knows when it is broken. **Owner:** Platform team.

**Value:** Enablement: ROIC's own team proves every LiteLLM control with tests after each change, without us.

### 7a. Grant app dev a forbidden model, then test (changes the platform)

- **Before you run:** This gives app dev roic-reasoning, the model it was refused in Step 2, then runs the tests, 28 checks against the live gateway; watch for two FAIL lines, then CHECKS FAILED.
- **Run:** `make step-7a`
- **Point at:** the line matching `^CHECKS FAILED`
- **Land:** You just saw the tests failed on exactly the two checks they should: the refused call now succeeds, and app dev's profile changed.
- **Boundary (on screen):** The tests cover the controls in this lab, not every possible misconfiguration.
- **Note:** Grants app dev roic-reasoning (scripts/break_control.py grant), then make test: 28 checks.
- **Note:** Expected: FAIL G2 (gateway call) and FAIL AUDIT G2 (team record), then CHECKS FAILED.
- **Note:** Never replayed. make demo, the console and make preflight revert on exit, including Ctrl-C; not after a hard kill.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Q:** Why two failures, not one? **See:** G2 gateway call plus G2 audit of the team record

```bash
python3 scripts/break_control.py grant && make -s test 2>&1 | grep -E '^(FAIL|ALL|CHECKS)'
```

### 7b. Put it back, test again (changes the platform)

- **Before you run:** This takes roic-reasoning away from app dev again, back to its row in the team table, then runs the same tests; watch the last line: ALL CHECKS PASSED.
- **Run:** `make step-7b`
- **Point at:** the line matching `^ALL CHECKS PASSED`
- **Land:** You just saw back to baseline: all 28 checks pass.
- **Boundary (on screen):** A green run proves these checks, on this run.
- **Note:** Reverts the grant, reruns the same 28 checks; expect ALL CHECKS PASSED.
- **Note:** Same command after each config edit, upgrade or new team. Lab guide: LAB-GUIDE.md.
- **Note:** The console shows the outcome again on this beat.
- **While it runs (5–60 s; the timer shows it):** the gateway's checks, in order: key, limits, guardrail, model, spend log.
- **Q:** How long does make test take? **See:** about a minute; LAB-GUIDE.md Step 7

```bash
python3 scripts/break_control.py revert && make -s test 2>&1 | grep -E '^(FAIL|ALL|CHECKS|[0-9]+ of)'
```

## If something breaks

- A beat shows ✗: press `r` (or `make replay-<id>`); the output is labeled RECORDED with its time. Never present a recorded run as live.
- Models slow or cold: `make warm`, then continue. Preflight sets the keep-alive to 2 hours.
- Gateway down: `make up` (about 1 minute), then `make preflight`.
- Left broken after the break beat (Step 7): `python3 scripts/break_control.py revert` (`make demo`, `make console` and `make preflight` try this on exit, including Ctrl-C, and say if it failed; a killed process or a lost machine does not, so check app-dev's models after any crash).
- Optional extra (cut first): `make webui`, sign in as dev@roic.example, show the model list and an SSN refused in the chat. Lab guide: "Optional: the app developer's view".
- Optional extra: Langfuse at http://127.0.0.1:3000 shows each call's trace with team, tokens and cost.
