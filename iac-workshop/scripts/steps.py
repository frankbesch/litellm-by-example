"""The workshop, as data: every step and beat, the real command it runs, the config it relies on, and the
one line that proves it. Used by `make step-<id>`, `make demo`, `make preflight`, `make console`, and to
generate docs/facilitator.md. Commands are plain shell, exactly what a customer would type.

Keys stay as variables ($APP_DEV_KEY ...). They are loaded from clients/keys.env and never printed.
"""

GW = "http://127.0.0.1:4000"
# Compose project name, set once in project.env. Containers are named <project>-<service>-1.
PROJECT = __import__("os").environ.get("ROIC_PROJECT") or next(
    l.split("=", 1)[1].strip() for l in (__import__("pathlib").Path(__file__).resolve().parent.parent / "project.env")
    .read_text().splitlines() if l.startswith("ROIC_PROJECT "))
OUTCOME = ("By the end, ROIC's platform team can stand this up, prove every control with a test, "
           "and see the tests fail when we break a control on purpose.")
CURL_CHAT = ("curl -s --max-time 60 {flags}$GW/v1/chat/completions -H \"Authorization: Bearer ${key}\" "
             "-H 'Content-Type: application/json' -d '{body}'")


def chat(key, model, prompt, max_tokens=20, flags=""):
    body = ('{"model":"%s","max_tokens":%d,"messages":[{"role":"user","content":"%s"}]}'
            % (model, max_tokens, prompt))
    return CURL_CHAT.format(flags=flags, key=key, body=body)


# Each step: need (the customer's words), owner at ROIC, and the beats.
# Each beat:
#   cmd      shell command, run from the repo root with keys loaded
#   what     the command in plain English, a partial sentence shown beside it
#   tone     'red' when the proof line shows a block or a failed check (the console tints it red)
#   more     learn-more links shown after the run: (label, URL or /files/ path)
#   config   [(file, anchor text, number of lines)] shown beside the command; line numbers are found at run time
#   proof    regex; the first matching output line is the ▶ line (from the gateway, the tests or the network itself; 6a quotes the landing doc)
#   predict  (practice mode) one question, <= 15 words, that `expect` answers exactly
#   stage    (practice mode) where the beat sits on the request path: auth, limits, gate1, router, gate2, spend,
#            callbacks, tool-gate, or platform (startup, tests, landing, break/repair; not one request)
#   expect   what the proof line means, in one sentence ("You just saw ...")
#   notes    facilitator notes, 2-4 terse bullets: what to show, what to point at, what the proof line means, where to read more
#   boundary what this does NOT prove
#   ask      likely questions: (question, where the answer is: a doc, a row, a beat), the pointer under 15 words
#   mutates  True if the beat changes the platform (never replayed)
#   slow     True if it calls a model in a loop or runs the tests (the console shows a timer)
#   before   shown before the run on the console: ONE sentence. First, in plain words, what the command
#            does; then "; watch ..." names the line to look at. A term new to the audience is defined here in a few words.
#   onplatform   one "On the platform:" line, only where docs/platform-landing.md covers it; keeps its "confirm" markers
#   cut      True if the beat is off the main path: an optional extra, folded into a neighbour or moved to Q&A.
#            `make demo` and the console's arrow keys skip it (ALL=1 make demo walks every beat); preflight still checks it
#   show     a screen to switch to (Admin UI, Langfuse) after the terminal proof
#   value    (step) the one sentence that sells the step to its owner, naming LiteLLM
#   needs    (step) which of the customer's three needs it answers: Governance, Security and compliance, Tokenomics
#   inputs   your-turn beats: [{name, label, choices or None for free text, default}]; passed to cmd as env vars,
#            never pasted into the shell text. Preflight and the recorded run use the defaults.
#   require_default  regexes that must also match when the run uses the default inputs (so the recorded run is the
#            intended case); a run with the room's own picks is not held to them
STEPS = [
    {
        "id": "0", "title": "Start the platform",
        "value": "Platform: LiteLLM gives ROIC one governed entry point for every AI call, and the same software runs on a private AI platform.",
        "needs": "Governance",
        "need": "One governed entry point ROIC controls", "owner": "Platform team",
        "beats": [
            {"id": "0a", "more": [('LiteLLM health checks', 'https://docs.litellm.ai/docs/proxy/health'), ('LiteLLM in production', 'https://docs.litellm.ai/docs/proxy/prod')], "what": "checks the gateway's readiness, then lists each service and its status", "title": "Gateway is up",
             "before": "This asks the gateway whether it is ready, then lists every service and its state (make up, the one command that starts them all, started them); watch the green line: HTTP 200 is the web's code for OK.",
             "predict": 'Is the gateway ready, and what state is each service in?', "stage": "platform",
             "cmd": "curl -s -o /dev/null -w 'gateway readiness: HTTP %{http_code}\\n' $GW/health/readiness"
                    " && make -s ps | sort | awk -F'\\t' '{ printf \"%-17s %s\\n\", $1, $2 }'",
             "config": [("compose.yaml", "networks:\n  edge:", 6), ("compose.yaml", "  client:\n", 7)],
             "proof": r"gateway readiness: HTTP 200",
             "expect": "the gateway answered ready; below it, each service and its state from make ps.",
             "notes": ["Proof: readiness HTTP 200 only. Below it, one row per container with its state; the rows are shown, not checked.",
                       "Config pane: compose.yaml networks, then the client service. Its networks: [edge] line is compose.yaml line 114, just below the pane.",
                       "200 does not mean every control works: with Postgres down it stays 200 (db field: disconnected). docs/limits.md."],
             "boundary": "HTTP 200 means the gateway answers, not that every control works: it stays 200 with its database down. On a private AI platform, Kubernetes network policy replaces these Docker networks: confirm it for ROIC's platform build.",
             "ask": [("What if the gateway's database goes down?", "docs/limits.md, database-down row"), ("Why Ollama and not vLLM or NIM?", "docs/platform-landing.md section 1, Models row")]},
        ],
    },
    {
        "id": "1", "title": "One URL, local models only",
        "value": "Platform: with LiteLLM, models stay inside ROIC behind one URL, and the model behind a name can change without touching an app.",
        "needs": "Governance",
        "need": "Inference stays on ROIC's machines, through one entry point", "owner": "Platform team",
        "beats": [
            {"id": "1a", "what": "lists the model names the data science key may use", "title": "One URL serves ROIC's model names",
             "before": "This asks the gateway for its model list, with the data science team's key; watch the names: all four are ROIC's own model names.",
             "cut": True,   # folded into 1b: its config line shows the name-to-model mapping
             "predict": 'Whose model names does the team see, and does it hold a provider key?', "stage": "auth",
             "cmd": "curl -s $GW/v1/models -H \"Authorization: Bearer $DATA_SCIENCE_KEY\" | jq -r '.data[].id' | sort",
             "config": [("litellm/config.yaml", "model_list:", 7)],
             "proof": r"^roic-reasoning$",
             "expect": "data science's key lists four names, all ROIC's own; the catalog is the gateway's.",
             "notes": ["Four aliases come back; litellm/config.yaml model_list maps each to a local model.",
                       "Teams hold virtual keys only; provider credentials stay in the gateway."],
             "boundary": "The names are a catalog, not a guarantee of quality: model choice stays a team decision.",
             "ask": [("Where do provider keys live?", "litellm/config.yaml model_list; teams get virtual keys")]},
            {"id": "1b", "more": [('Model aliases in the config', 'https://docs.litellm.ai/docs/proxy/configs'), ('Cost tracking', 'https://docs.litellm.ai/docs/proxy/cost_tracking')], "what": "sends one prompt as data science, keeps three gateway headers, shows the cost in dollars", "title": "A call: who served it, what it cost",
             "before": "This sends one prompt, a question, to the model name roic-fast with the data science key, and prints three labels, called headers, that the gateway adds to its reply; watch the green line: it ends in ollama:11434, the model server on this laptop.",
             "onplatform": "On the platform: a GPU model-serving layer replaces Ollama and serves the models on GPUs. In LiteLLM, the platform team changes three settings for roic-fast: the server address, the model string and the credential. Teams keep calling roic-fast.",
             "predict": 'Where does this call go, and who prices it?', "stage": "router",
             "cmd": chat("DATA_SCIENCE_KEY", "roic-fast", "In one sentence: why use one AI gateway?", 30,
                         "-D - -o /dev/null ")
                    + " | grep -iE '^x-litellm-(model-api-base|model-group|response-cost):'"
                    + " | awk 'tolower($1) == \"x-litellm-response-cost:\" { printf \"%s $%.6f\\n\", $1, $2; next } { print }'",
             "config": [("litellm/config.yaml", "- model_name: roic-fast ", 6)],
             "proof": r"x-litellm-model-api-base: http://ollama:11434",
             "require": [r"(?i)x-litellm-response-cost: \$\d+\.\d{6}"],
             "expect": "the gateway's own labels name the server that answered, ollama, the model server on this laptop, and give the cost.",
             "notes": ["Point at x-litellm-model-api-base (ollama:11434), response-cost in dollars, model-group roic-fast.",
                       "Config pane: alias roic-fast, the granite model behind it, input and output cost per token.",
                       "Prices are placeholders; derivation in docs/showback.md section 2. Isolation is proven separately in 1c."],
             "boundary": "The api-base label proves which server answered this call; it does not prove that teams are blocked from calling that server directly. "
                         "That is a separate check, and it is the next run in this step: a team machine tries to reach both servers by name. The price is a placeholder for ROIC's internal rate card.",
             "ask": [("How much latency does the gateway add?", "docs/limits.md, latency row"), ("How do you price tokens on owned hardware?", "docs/showback.md section 2, rate card")]},
            {"id": "1c", "more": [('Platform landing plan: networks', '/files/platform-landing.md')], "tone": "red", "what": "from the client container, tries the model server and the ticket server directly", "title": "Bypass the gateway: not found by name",
             "before": "From the client container, which plays a team machine, this tries to reach the model server and the ticket tool server directly, skipping the gateway; watch both lines: UNREACHABLE means the team machine cannot even find the server by its name.",
             "predict": 'Can a team machine reach the model or tool servers directly?', "stage": "platform",
             "cmd": f"docker exec -w /work {PROJECT}-client-1 python probe.py ollama 11434"
                    f" && docker exec -w /work {PROJECT}-client-1 python probe.py mcp-tickets 8000",
             "config": [("compose.yaml", "  ollama:\n", 9)],
             "proof": r"ollama:11434\s+UNREACHABLE \(name not resolvable",
             "require": [r"mcp-tickets:8000\s+UNREACHABLE \(name not resolvable"],
             "expect": "from a team machine, neither the model server nor the ticket tool server can be found by name.",
             "notes": [f"Runs inside {PROJECT}-client-1; both probes print UNREACHABLE (name lookup fails).",
                       "Config pane: the ollama service; its networks: [models] line is compose.yaml line 84, just below the pane. The client is on edge only (line 114); litellm joins both.",
                       "make test (Step 7) repeats the probe by IP. Admins of the Docker host are out of scope."],
             "boundary": "This checks two servers, by name, from one team machine. Step 7's tests also try both by IP address, and neither connects. "
                         "Network isolation does not stop someone with admin rights on the machine that runs Docker.",
             "ask": [("Is that by name only?", "make test also probes by IP (Step 7)")]},
            {"id": "1d", "what": "sends one prompt to roic-fast-openai and keeps two gateway headers", "title": "Different endpoint type, same door",
             "before": 'This calls a second model name, roic-fast-openai, which reaches the same model server through a different interface; watch the address line: it ends in /v1.',
             "predict": 'Does a second endpoint type work behind the same URL and key?', "stage": "router",
             "cut": True,
             "cmd": chat("DATA_SCIENCE_KEY", "roic-fast-openai", "Say OK.", 5, "-D - -o /dev/null ")
                    + " | grep -iE '^x-litellm-(model-api-base|model-group):'",
             "config": [("litellm/config.yaml", "- model_name: roic-fast-openai", 7)],
             "proof": r"x-litellm-model-api-base: http://ollama:11434/v1",
             "expect": "a second backend type, an OpenAI-compatible endpoint, sits behind the same URL and key.",
             "notes": ["Same Ollama, reached via its /v1 OpenAI-compatible API under a second alias.",
                       "Mirrors how a GPU serving endpoint is registered (openai/ prefix, api_base, token). Not a GPU endpoint itself."],
             "boundary": "This is the same local server, reached through its OpenAI-compatible interface. It is not a GPU serving endpoint.",
             "ask": [("What changes on the platform?", "docs/platform-landing.md section 1")]},
        ],
    },
    {
        "id": "2", "title": "Different teams, different rights",
        "value": "Team leads: LiteLLM teams and virtual keys give each team its own models, budget and limits, set in one place.",
        "needs": "Tokenomics",
        "need": "Data science, ops automation and app dev need different models, tools and limits",
        "owner": "Team leads",
        "beats": [
            {"id": "2a", "what": "lists the model names app dev's key may use", "title": "App dev sees only its models",
             "before": "This asks the gateway for the model list, with the app development team's key; watch the one line: only two names come back.",
             "cut": True,   # folded into 2b, which now lists the models first
             "predict": "Which models does app dev's key list?", "stage": "auth",
             "cmd": "curl -s $GW/v1/models -H \"Authorization: Bearer $APP_DEV_KEY\" | jq -r '[.data[].id] | sort | join(\", \")'",
             "config": [("scripts/seed.py", "TEAMS = {", 6)],
             "proof": r"^roic-embed, roic-fast$", "appdev": True,
             "expect": "app dev's key lists only the fast and embedding models.",
             "notes": ["App dev's key returns two aliases: roic-embed, roic-fast.",
                       "Policy source: TEAMS in scripts/seed.py."],
             "boundary": "On the platform, each project maps to a LiteLLM team (confirm for ROIC's platform build); mapping sign-in groups from the identity provider, or IdP, is the infra lead's decision.",
             "ask": [("Who maintains the team table?", "scripts/seed.py TEAMS; platform projects in docs/platform-landing.md")]},
            {"id": "2b", "more": [('Virtual keys', 'https://docs.litellm.ai/docs/proxy/virtual_keys'), ('Team budgets and limits', 'https://docs.litellm.ai/docs/proxy/team_budgets')], "tone": "red", "what": "lists app dev's models, then asks for roic-reasoning and prints the refusal", "title": "A model it may not use: refused with 403",
             "before": "This lists the models app dev's key may use, then asks for roic-reasoning, which is not on app dev's row of the team table in the config; watch the line that starts 'The requested model': HTTP 403, below it, is the web's code for 'not allowed'.",
             "predict": 'What HTTP status does the gateway return, and does it say why?', "stage": "auth",
             "cmd": "curl -s $GW/v1/models -H \"Authorization: Bearer $APP_DEV_KEY\" | jq -r '[.data[].id] | sort | join(\", \")'"
                    " && " + chat("APP_DEV_KEY", "roic-reasoning", "hi", 5, "-w '\\nHTTP %{http_code}\\n' ")
                    + " | jq -Rr 'fromjson? // . | if type==\"object\" then .error.message else . end'",
             "config": [("scripts/seed.py", "TEAMS = {", 6)],
             "proof": r"not available for this API key", "require": [r"^HTTP 403$", r"^roic-embed, roic-fast$"], "appdev": True,
             "expect": "app dev's key lists two models, and the gateway refused a third, roic-reasoning, with HTTP 403.",
             "notes": ["Line 1: app dev's allowed aliases. Then the 403 message and status for roic-reasoning.",
                       "The 403 text does not separate 'not permitted' from 'unknown alias'; 2d shows the alias exists.",
                       "The check reads the requested model field only, never prompt content."],
             "boundary": "The 403 message covers two cases, key not allowed or no such model name, and does not say which. The team table shows what each team may use, not that a name exists; a call from data science to roic-reasoning shows that it does. Only app dev's list is shown here. The access check reads only the model name, not the prompt.",
             "ask": [("Team or key: which wins?", "key allow-list is a subset of the team's"), ("Who maintains the team table?", "scripts/seed.py TEAMS; platform projects in docs/platform-landing.md")]},
            {"id": "2c", "what": "creates a demo team limited to 2 calls a minute, then sends three calls", "title": "A rate limit, tripped live",
             "before": "This creates a fresh demo team limited to 2 requests a minute, then sends three calls and prints the gateway's reason for the refusal; watch the line of three numbers: 200, 200, then 429, the web's code for 'too many requests'.",
             "predict": 'With 2 requests per minute, what do calls one, two and three return?', "stage": "limits",
             "cut": True,
             "cmd": "python3 scripts/demo_keys.py rate && . clients/demo-keys.env && for i in 1 2 3; do "
                    + chat("DEMO_RATE_KEY", "roic-fast", "hi", 3, "-o /dev/null -w '%{http_code} ' ")
                    + "; done; echo; "
                    + chat("DEMO_RATE_KEY", "roic-fast", "hi", 3) + " | jq -r '.error.message' | cut -d, -f1",
             "config": [("scripts/demo_keys.py", "team = gw.call", 2)],
             "proof": r"^200 200 429\s*$",
             "require": [r"(?i)rate limit"],
             "expect": "a team with 2 requests per minute got allowed, allowed, then HTTP 429.",
             "notes": ["Creates a throwaway team at 2 rpm (scripts/demo_keys.py); real team quotas untouched.",
                       "Expected status sequence: 200 200 429; the error message names the rate limit.",
                       "One replica here; counters across replicas need Redis."],
             "boundary": "This ran on one copy of the gateway. With several copies, the per-minute counters need a shared store, Redis.",
             "ask": [("What happens across replicas?", "Redis shared counters; docs/platform-landing.md, Replicas row")]},
            {"id": "2d", "more": [('Teams and users', 'https://docs.litellm.ai/docs/proxy/users')], "what": "sends one prompt as the chosen team and model, then reads the gateway's log of it", "title": "Same model, a team that may use it",
             "before": "This sends one chat prompt with data science's key, asking for roic-reasoning, the model app dev was refused; watch the line that starts with GATEWAY: it says SERVED, with HTTP 200.",
             "predict": 'Who decides your call first, and does it say why?', "stage": "auth",
             "cmd": "python3 scripts/try_it.py",
             "config": [("scripts/seed.py", "TEAMS = {", 6)],
             "inputs": [{"name": "TEAM", "label": "Team", "choices": ["data-science", "ops-automation", "app-dev"], "default": "data-science"},
                        {"name": "MODEL", "label": "Model",
                         "choices": ["roic-fast", "roic-reasoning", "roic-fast-openai", "roic-embed", "gpt-4o"],
                         "default": "roic-reasoning"}],
             "proof": r"^GATEWAY (SERVED|BLOCKED|REFUSED|RATE-LIMITED)",
             "require_default": [r"^GATEWAY SERVED HTTP 200 by roic-reasoning", r"^charged to\s+team data-science"],
             "expect": "the gateway's decision for this team and this model, on the GATEWAY line, with its reason when it refuses.",
             "notes": ["Your turn: TEAM and MODEL pickers; defaults data-science + roic-reasoning give SERVED 200.",
                       "GATEWAY line = gateway decision; the lines below come from its log. Model text is not proof.",
                       "Other outcomes: 403 (not on the team row), 429 (app dev over 3/min), 400 (chat sent to roic-embed)."],
             "boundary": "One call shows one team and one model, not every name on the list. The lines under GATEWAY come from the gateway's log of this call; the model's reply is model text, not proof. A call can end other ways: app dev allows only 3 calls a minute, so a fourth gets HTTP 429 (too many requests), and a chat prompt to roic-embed gets HTTP 400 (an embedding model does not chat).",
             "ask": [("Why not give every team the top model?", "docs/showback.md section 4"), ("What does gpt-4o do?", "not in model_list: 403"), ("What happens if I pick roic-embed?", "ops: 403; data science, app dev: 400 from the model server")],
             "slow": True},
        ],
    },
    {
        "id": "3", "title": "Agent tools, controlled and counted",
        "value": "Ops and app dev: LiteLLM is also the MCP gateway, so agents get only the tools their key allows, and every tool call is priced.",
        "needs": "Governance · Tokenomics",
        "need": "Agents use internal tools, exposed and accounted for in one place", "owner": "Ops automation, app dev",
        "beats": [
            {"id": "3a", "more": [('LiteLLM MCP gateway', 'https://docs.litellm.ai/docs/mcp')], "what": "runs the agent with the ops key: tools from the gateway, then its answer", "title": "Ops agent: tools granted by the gateway",
             "before": 'This runs a small agent with the ops key and asks it about payroll; watch the second line that starts with [gateway]: the tools the gateway allows this key.',
             "onplatform": "On the platform: each real tool is registered in LiteLLM as an MCP server, with a list of allowed tools and a price per call.",
             "predict": 'Which tools does the gateway hand the ops agent?', "stage": "tool-gate",
             "cmd": f"docker exec -w /work {PROJECT}-client-1 python agent.py OPS_AUTOMATION_KEY"
                    " \"Is payroll healthy? If not, what ticket covers it?\"",
             "config": [("litellm/config.yaml", "mcp_servers:", 9)],
             "proof": r"\[gateway\] tools allowed for OPS_AUTOMATION_KEY: .*roic_tickets",
             "require": [r"^\[tool call \d+\] roic_\w+-\w+\(", r"^\[tool result\] (?!\{\"error\")\S",
                         r"^\[answer\] \S"],
             "expect": "the gateway's list of tools for the ops key, tickets among them, then the agent's tool call, its result and its answer below it.",
             "notes": [f"Agent runs in {PROJECT}-client-1 with the ops key; the second [gateway] line lists granted tools.",
                       "Config pane: mcp_servers block and the per-call tool price. Team grants are not in this file: scripts/seed.py lines 13-15.",
                       "Answer text varies; the grant does not. Per-call tool charges appear in 5a."],
             "boundary": "The answer text varies run to run; the tool grant does not. This output is the agent's own; the gateway's record of each tool call is in Step 5's showback.",
             "ask": [("A tool returns an SSN. What catches it?", "docs/limits.md, tool-returns-an-SSN row"), ("Why client-side agent, not Langflow?", "clients/agent.py; grants and prices stay at the gateway"), ("What does a tool call cost?", "litellm/config.yaml mcp_servers prices; showback in 5a")],
             "slow": True},
            {"id": "3b", "what": "runs the same agent with app dev's key", "title": "Same agent, app dev's key",
             "before": "This runs the same agent code with app dev's key and asks about a ticket; watch the second [gateway] line: one tool only, docs search.",
             "cut": True,   # folded into 3c, which shows the refusal
             "predict": "Same code, app dev's key: which tools does the agent get?", "stage": "tool-gate",
             "cmd": "docker exec -w /work " + PROJECT + "-client-1 python agent.py APP_DEV_KEY \"What is the status of ticket INC-1043?\"",
             "config": [("scripts/seed.py", "\"app-dev\":", 1)],
             "proof": r"\[gateway\] tools allowed for APP_DEV_KEY: \['roic_docs-search_docs'\]", "appdev": True,
             "expect": "the same code, with app dev's key, got only the docs tool.",
             "notes": ["Same clients/agent.py, app dev key: the tool list shrinks to roic_docs-search_docs.",
                       "Enforcement (403) is shown in 3c."],
             "boundary": "The list shows what the agent was offered, not that a call is refused; a call to the ticket server through the gateway with app dev's key is refused with 403.",
             "ask": [("Could app dev just call the tool anyway?", "beat 3c: 403 with reason")],
             "slow": True},
            {"id": "3c", "more": [('MCP gateway: tool access', 'https://docs.litellm.ai/docs/mcp')], "tone": "red", "what": "calls the ticket server through the gateway, with the ops key and then app dev's", "title": "Call the ticket server anyway: refused",
             "before": "This calls the ticket tool server through the gateway, first with the ops key, then with app dev's key; watch the second line: HTTP 403, with the gateway's reason.",
             "predict": 'Same ticket endpoint: what happens to ops, and to app dev?', "stage": "tool-gate",
             "cmd": "for k in OPS_AUTOMATION_KEY APP_DEV_KEY; do"
                    " docker exec -w /work " + PROJECT + "-client-1 python mcp_probe.py $k roic_tickets; done",
             "config": [("litellm/config.yaml", "  roic_tickets:", 8)],
             "proof": r"APP_DEV_KEY\s+-> roic_tickets: HTTP 403",
             "require": [r"OPS_AUTOMATION_KEY\s+-> roic_tickets: HTTP 200"],
             "expect": "the same tool server: ops allowed, app dev refused with the gateway's reason.",
             "notes": ["Two probes through the gateway: ops gets 200, app dev gets 403 plus a reason.",
                       "Config pane: roic_tickets with allow_all_keys: false; access only by explicit team grant.",
                       "LiteLLM also supports per-tool allowlists; this lab grants per server."],
             "boundary": "Grants are per server here; LiteLLM can also allowlist single tools.",
             "ask": [("Some tutorials turn Allow All Keys on. Why not here?", "litellm/config.yaml, allow_all_keys: false")]},
            {"id": "3d", "what": "makes one ticket lookup, then finds and reconciles it in the spend log", "title": "One tool call, priced and reconciled",
             "cut": True,   # cut for time: Step 5's showback shows the same ticket-tool charge
             "before": "This makes one ticket lookup with the ops key, then finds that call in the spend log, the gateway's record of every call and its cost; watch the last line: one call, $0.005, and MATCH.",
             "predict": 'One ticket lookup: who is charged, and does it reconcile?', "stage": "tool-gate",
             "cmd": "T=$(date -u +%Y-%m-%dT%H:%M:%SZ) && docker exec -w /work " + PROJECT + "-client-1 python tool_call.py OPS_AUTOMATION_KEY"
                    " roic_tickets-get_ticket '{\"ticket_id\": \"INC-1042\"}' && for i in 1 2 3 4 5; do sleep 4;"
                    " python3 scripts/showback.py --since \"$T\" | grep 'roic_tickets/get_ticket' && break; done",
             "config": [("litellm/config.yaml", "  roic_tickets:", 8)],
             "proof": r"tool\s+ops-automation\s+roic_tickets/get_ticket\s+success.*MATCH",
             "require": [r"\[gateway\] OPS_AUTOMATION_KEY called roic_tickets-get_ticket"],
             "expect": "one ticket lookup went through the gateway and was charged to ops at the configured price; the recomputed cost matches.",
             "notes": ["One get_ticket call as ops, then showback --since finds it: $0.005, MATCH.",
                       "MATCH = cost recomputed from the configured per-call price equals the logged cost."],
             "boundary": "The $0.005 is an assumed price; ROIC decides what a tool call costs.",
             "ask": [("The agent retries a tool call. Charged twice?", "docs/limits.md, retry row"), ("Who sets a tool's price?", "docs/showback.md section 2")],
             "slow": True},
        ],
    },
    {
        "id": "4", "title": "Compliance: block, mask, check",
        "value": "Compliance: LiteLLM guardrails block or mask sensitive data before any model sees it, and the gateway keeps a record for audit.",
        "needs": "Security and compliance",
        "need": "Prevent or flag sensitive data in prompts, responses and tool calls", "owner": "Compliance",
        "beats": [
            {"id": "4a", "more": [('Content filter guardrail', 'https://docs.litellm.ai/docs/proxy/guardrails/litellm_content_filter'), ('Guardrails quick start', 'https://docs.litellm.ai/docs/proxy/guardrails/quick_start')], "tone": "red", "what": "sends a prompt with a made-up SSN and prints the gateway's refusal", "title": "A social security number: blocked at the gateway",
             "before": 'This sends a prompt with a made-up social security number, an SSN; watch the first line: a guardrail, a check the gateway runs on every prompt, blocks it.',
             "onplatform": "On the platform: the same built-in filter, with the same block and mask actions. The rules may move from this file to the LiteLLM UI or database: confirm.",
             "predict": 'Does a model see the SSN prompt, or is it refused first?', "stage": "gate1",
             "cmd": chat("OPS_AUTOMATION_KEY", "roic-fast", "Customer SSN 123-45-6789 is late.", 20,
                         "-w '\\nHTTP %{http_code}\\n' ")
                    + " | jq -Rr 'fromjson? // . | if type==\"object\" then .error.message else . end'",
             "config": [("litellm/config.yaml", "  - guardrail_name: pii-block", 8)],
             "proof": r"Content blocked: us_ssn pattern detected",
             "expect": "the gateway's guardrail refused the prompt with HTTP 400 and named the pattern it matched.",
             "notes": ["Proof: 'Content blocked: us_ssn pattern detected', HTTP 400.",
                       "Config pane: pii-block guardrail, us_ssn BLOCK, mode pre_call (runs before any model call).",
                       "Refused prompts still land unmasked in spend log and Langfuse; retention is Compliance's call."],
             "boundary": "Pattern filters match formats, not meaning. A refused prompt is still recorded, unmasked, in the gateway's spend log as a failure and in Langfuse: blocking is not the same as not storing.",
             "ask": [("Does masking hold on a streamed reply?", "docs/limits.md, streaming row"), ("Where does the blocked SSN go?", "spend log and Langfuse; docs/showback.md section 1"), ("Can a caller turn a guardrail off?", "request-level opt-outs tested; key or team override is Enterprise"), ("Per-team guardrails?", "Enterprise; open source runs global guardrails")]},
            {"id": "4b", "more": [('Spend log retention', 'https://docs.litellm.ai/docs/proxy/spend_logs_deletion'), ('Logging to Langfuse', 'https://docs.litellm.ai/docs/proxy/logging')], "what": "sends a prompt with an email, then reads what the model received from the log", "title": "An email is masked: what the model actually received",
             "before": "This sends a prompt with an email address, then looks up that call in the gateway's own log; watch the line 'model saw': the address is masked, replaced by [EMAIL_REDACTED], before the model got it.",
             "predict": 'What does the model receive in place of the email?', "stage": "gate1",
             "cmd": "CID=$(" + chat("OPS_AUTOMATION_KEY", "roic-fast",
                                     "Draft a reply to jane.doe@roic.example about her VPN ticket.", 20, "-D - -o /dev/null ")
                    + " | awk 'tolower($1)==\"x-litellm-call-id:\" {print $2}' | tr -d '\\r')"
                    " && python3 scripts/lookup.py \"$CID\"",
             "config": [("litellm/config.yaml", "  - guardrail_name: pii-mask", 7)],
             "proof": r"model saw .*\[EMAIL_REDACTED\]",
             "expect": "the call went through, but the model received [EMAIL_REDACTED], and the gateway's log proves it.",
             "notes": ["Takes the call id from response headers; scripts/lookup.py reads that spend-log row.",
                       "'model saw' shows [EMAIL_REDACTED]: evidence from the gateway record, not the reply.",
                       "Settings: store_prompts_in_spend_logs, maximum_spend_logs_retention_period. Langfuse retains separately."],
             "boundary": "The gateway keeps prompt text in its log (the setting store_prompts_in_spend_logs): Compliance decides retention.",
             "ask": [("Is the stored prompt a risk?", "docs/showback.md section 1; LiteLLM spend-log retention docs"), ("Can I see the same call in the tracing tool?", "Langfuse, http://127.0.0.1:3000, Traces")],
             "slow": True},
            {"id": "4c", "more": [('Custom regex patterns', 'https://docs.litellm.ai/docs/proxy/guardrails/litellm_content_filter'), ('Model-based PII: Presidio', 'https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2'), ('Lab guide', '/files/LAB-GUIDE.md')], "what": "sends the same IBAN compact and spaced, and prints each HTTP code", "title": "The filter's limit, shown honestly",
             "before": 'This sends the same bank account number, an IBAN, twice, once compact and once with spaces; watch the two codes: 400 means blocked, 200 means it got through.',
             "predict": 'Which IBAN form is refused, and which one gets through?', "stage": "gate1",
             "cmd": "for iban in DE89370400440532013000 'DE89 3704 0044 0532 0130 00'; do printf '%-30s ' \"$iban\"; "
                    + chat("OPS_AUTOMATION_KEY", "roic-fast", "Refund to IBAN '\"$iban\"' today.", 5,
                           "-o /dev/null -w 'HTTP %{http_code}\\n' ")
                    + "; done",
             "config": [("litellm/config.yaml", "pattern_name: iban", 1)],
             "proof": r"DE89 3704 0044 0532 0130 00\s+HTTP 200",
             "require": [r"DE89370400440532013000\s+HTTP 400"],
             "expect": "the compact IBAN is refused; the same IBAN with spaces gets through.",
             "notes": ["Same IBAN twice: compact gets 400, spaced gets 200.",
                       "Built-in regex is format-based. Fix: custom pattern (LAB-GUIDE.md exercise 5) or Presidio."],
             "boundary": "Pattern filters reduce leaks; they do not prevent them.",
             "ask": [("What would you add for ROIC?", "LAB-GUIDE.md exercise 5; LiteLLM Presidio guardrail docs")]},
            {"id": "4d", "what": "sends your prompt as the chosen team and model, then reads the gateway's log", "title": "Your turn: type anything; the gateway decides",
             "cut": True,   # cut for time: 4a, 4b and 4c already show block, mask and the limit
             "before": "Your turn: try to get a social security number, an email or an IBAN past the gateway; type any prompt, and this sends it and prints the gateway's decision and its record; watch the GATEWAY line, then 'model saw': what the model received.",
             "predict": 'Will your prompt be blocked, masked or served, and what does the record show?', "stage": "gate1",
             "cmd": "python3 scripts/try_it.py",
             "config": [("litellm/config.yaml", "  - guardrail_name: pii-block", 8)],
             "inputs": [{"name": "PROMPT", "label": "Prompt", "choices": None,
                         "default": "Email jane.doe@roic.example the VPN fix."},
                        {"name": "TEAM", "label": "Team", "choices": ["data-science", "ops-automation", "app-dev"], "default": "data-science"},
                        {"name": "MODEL", "label": "Model", "choices": ["roic-fast", "roic-reasoning"], "default": "roic-fast"}],
             "proof": r"^GATEWAY (SERVED|BLOCKED|REFUSED|RATE-LIMITED)",
             "expect": "your prompt was blocked, masked or served, and, for a served call, the gateway's own record shows what the model received and what it cost.",
             "notes": ["Free-text prompt plus team and model; the default sends an email address (masked, served).",
                       "Read the GATEWAY line, then 'model saw'. Spelled-out numbers and spaced IBANs pass."],
             "boundary": "Pattern filters match formats: a spaced IBAN or a number in words gets through (the IBAN check showed one).",
             "ask": [("What if I spell the SSN out in words?", "passes: pattern filters match format only")],
             "slow": True},
        ],
    },
    {
        "id": "5", "title": "Who used what, and what it cost",
        "value": "Finance: LiteLLM records the cost of every call by team, model and tool, so spend tracking comes built in.",
        "needs": "Tokenomics",
        "need": "Usage and cost by team, model and tool, with budgets", "owner": "Finance",
        "beats": [
            {"id": "5a", "more": [('Cost tracking', 'https://docs.litellm.ai/docs/proxy/cost_tracking'), ('Showback method', '/files/showback.md')], "what": "prints the ops team's rows of the showback report", "title": "Showback by team, model and tool",
             "before": "This prints showback, a report of who used what and what it cost, for the ops team; watch the ticket-tool row: its calls and dollars come from the spend log, the gateway's record of every call and its cost.",
             "onplatform": "On the platform: the price is set per model in LiteLLM's Model Settings, as cost per million input and output tokens; ROIC replaces my assumed prices.",
             "predict": 'What does showback split spend by, and are token and tool cost separate?', "stage": "spend",
             "cmd": "python3 scripts/showback.py | sed -n '/^TYPE/,/^all/p' | grep -E '^(TYPE|---)|ops-automation'",
             "config": [("litellm/config.yaml", "  roic_tickets:", 8)],
             "proof": r"^tool\s+ops-automation\s+roic_tickets/get_ticket",
             "expect": "ops-automation's spend by model and tool, with token cost and tool cost in separate columns.",
             "show": "LiteLLM Admin UI, the gateway's admin web page, http://127.0.0.1:4000/ui → Usage: the same spend by team, as Finance would see it. make logins lists the user; keep the password off screen.",
             "notes": ["Rows filtered to ops-automation; token cost and tool cost in separate columns.",
                       "Ticket-tool row: call count and dollars straight from the spend log.",
                       "FAIL counts = refused calls: logged, cost zero. Rates are placeholders (docs/showback.md)."],
             "boundary": "Prices are placeholders; ROIC sets its own internal rate.",
             "ask": [("$1 budget, 50 parallel agents: how far over?", "docs/limits.md, budget row"), ("Why are there FAIL counts?", "refused calls: logged, cost zero"), ("Chargeback or showback?", "docs/showback.md section 3"), ("Why is the tool so expensive?", "assumed price in litellm/config.yaml"), ("The Admin UI warns about environment-credential login. Is that a risk?", "docs/platform-landing.md: authenticated ingress in front of the UI")]},
            {"id": "5b", "what": "sends one call with a person header, then reads that call's record", "title": "Spend per person, not only per team",
             "before": "This sends one call with a label that names the person, then looks up that call's record; watch the 'end user' line: the person is on the record.",
             "predict": 'Does showback work per person, and where does the person come from?', "stage": "spend",
             "cut": True,
             "cmd": "CID=$(" + chat("DATA_SCIENCE_KEY", "roic-fast", "Say OK.", 3,
                                     "-D - -o /dev/null -H 'X-OpenWebUI-User-Email: maria@roic.example' ")
                    + " | awk 'tolower($1)==\"x-litellm-call-id:\" {print $2}' | tr -d '\\r')"
                    " && python3 scripts/lookup.py \"$CID\" | head -3",
             "config": [("litellm/config.yaml", "  user_header_name:", 1)],
             "proof": r"^end user\s+maria@roic\.example",
             "expect": "the gateway recorded the person named in the header, on this exact call.",
             "notes": ["Sends X-OpenWebUI-User-Email: maria@roic.example; the record shows the end user.",
                       "Header trusted as sent. Per-person totals: python3 scripts/showback.py."],
             "boundary": "The header is trusted as sent; on the platform, the chat UI should take the user from the IdP so the forwarded identity is the signed-in one.",
             "ask": [("Can a client fake the user?", "header trusted as sent: attribution only")],
             "slow": True},
            {"id": "5c", "more": [('Showback method', '/files/showback.md')], "what": "recomputes the last hour of spend from the rate card", "title": "Every row reconciles to the rate card",
             "before": 'This recomputes the last hour of the spend log from the rate card; watch the last line: MATCH, with every row agreeing.',
             "predict": "Do the last hour's spend rows match the rate card?", "stage": "spend",
             "cut": True,
             "cmd": "python3 scripts/showback.py --since \"$(python3 -c \"import datetime as d; "
                    "print((d.datetime.now(d.timezone.utc)-d.timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ'))\")\""
                    " | tail -2",
             "config": [("scripts/showback.py", "Reconcile rules", 5)],
             "proof": r"MATCH: (\d+) of \1 rows match the rate card",
             "expect": "the last hour's spend log, recomputed from tokens and the rate card, matches row by row.",
             "notes": ["Recomputes the last hour from tokens × rate card; last line MATCH n of n.",
                       "Nonzero exit on any mismatch. After a price change, older rows mismatch (LAB-GUIDE.md exercise 3)."],
             "boundary": "This checks the gateway's prices, not its token counts: the counts are the gateway's own. The check uses today's rate card, so after a price change older rows show a mismatch.",
             "ask": [("What if a price changes?", "LAB-GUIDE.md exercise 3")]},
        ],
    },
    {
        "id": "6", "title": "From this laptop to a private AI platform",
        "value": "Platform: the same LiteLLM software runs on a Kubernetes-based private AI platform, so this pattern moves over; the table lists exactly what changes.",
        "needs": "Governance",
        "need": "Land it on the platform", "owner": "Infra lead",
        "beats": [
            {"id": "6a", "more": [('Platform landing plan', '/files/platform-landing.md')], "what": "prints four rows of the platform landing table", "title": "What changes on the platform",
             "before": "This prints four rows from the landing document in this repo, each one a laptop piece, a bar, then where it lands on the platform; watch the green row: it ends in 'confirm', the mark for anything to check against the target platform.",
             "predict": 'Does each laptop piece have a platform landing spot?', "stage": "platform",
             "cmd": "grep -E '^\\| (Docker networks|Ollama on CPU|`scripts/seed.py`|One LiteLLM replica)' docs/platform-landing.md"
                    " | cut -d'|' -f2,3 | sed -E 's/ *\\[[^]]*\\]\\([^)]*\\)//g; s/ *\\[[^]]*\\]//g; s/^ //'",
             "config": [("docs/platform-landing.md", "## 2. Decisions for the infra lead", 4)],
             "proof": r"Docker networks",
             "expect": "four laptop pieces, each with its platform landing spot, and the first two decisions the infra lead owns.",
             "notes": ["Four rows of docs/platform-landing.md section 1; 'confirm' = check against the target platform.",
                       "Config pane: section 2, the infra lead's decisions; identity mapping first.",
                       "The platform column is a plan, not a platform run."],
             "boundary": "The platform column is a plan, not a platform run, because this laptop runs in place of the platform. Check each item marked confirm against ROIC's own platform build.",
             "ask": [("What is the first thing to decide?", "docs/platform-landing.md section 2, identity mapping")]},
        ],
    },
    {
        "id": "7", "title": "Break it on purpose, watch the tests catch it",
        "value": "Enablement: ROIC's own team proves every LiteLLM control with tests after each change, without us.",
        "needs": "All three",
        "need": "ROIC repeats this without help, and knows when it is broken", "owner": "Platform team",
        "beats": [
            {"id": "7a", "more": [('Lab guide: run and break the tests', '/files/LAB-GUIDE.md')], "tone": "red", "what": "grants app dev roic-reasoning, then runs the 28 tests", "title": "Grant app dev a forbidden model, then test",
             "before": 'This gives app dev roic-reasoning, the model it was refused in Step 2, then runs the tests, 28 checks against the live gateway; watch for two FAIL lines, then CHECKS FAILED.',
             "predict": 'After the forbidden grant, which two checks fail?', "stage": "platform",
             "cmd": "python3 scripts/break_control.py grant && make -s test 2>&1 | grep -E '^(FAIL|ALL|CHECKS)'",
             "config": [("scripts/break_control.py", "if mode == \"grant\":", 2)],
             "proof": r"^CHECKS FAILED", "rc": "any",
             "require": [r"^FAIL\s+G2\s+app-dev key on a model its team may not use is refused",
                         r"^FAIL\s+AUDIT\s+G2 app-dev team profile"],
             "count": [(r"^FAIL", 2)],
             "expect": "the tests failed on exactly the two checks they should: the refused call now succeeds, and app dev's profile changed.",
             "notes": ["Grants app dev roic-reasoning (scripts/break_control.py grant), then make test: 28 checks.",
                       "Expected: FAIL G2 (gateway call) and FAIL AUDIT G2 (team record), then CHECKS FAILED.",
                       "Never replayed. make demo, the console and make preflight revert on exit, including Ctrl-C; not after a hard kill."],
             "boundary": "The tests cover the controls in this lab, not every possible misconfiguration.",
             "ask": [("Why two failures, not one?", "G2 gateway call plus G2 audit of the team record")],
             "mutates": True, "slow": True},
            {"id": "7b", "more": [('Lab guide: build it step by step', '/files/LAB-GUIDE.md')], "what": "removes that grant, then runs the 28 tests again", "title": "Put it back, test again",
             "before": 'This takes roic-reasoning away from app dev again, back to its row in the team table, then runs the same tests; watch the last line: ALL CHECKS PASSED.',
             "predict": 'After the revert, how many checks pass?', "stage": "platform",
             "cmd": "python3 scripts/break_control.py revert && make -s test 2>&1 | grep -E '^(FAIL|ALL|CHECKS|[0-9]+ of)'",
             "config": [("scripts/gates.sh", "if [ \"$team_rc\"", 5)],
             "proof": r"^ALL CHECKS PASSED",
             "expect": "back to baseline: all 28 checks pass.",
             "notes": ["Reverts the grant, reruns the same 28 checks; expect ALL CHECKS PASSED.",
                       "Same command after each config edit, upgrade or new team. Lab guide: LAB-GUIDE.md.",
                       "The console shows the outcome again on this beat."],
             "boundary": "A green run proves these checks, on this run.",
             "ask": [("How long does make test take?", "about a minute; LAB-GUIDE.md Step 7")],
             "mutates": True, "slow": True},
        ],
    },
]

# ---- Orientation: two console screens before the first command ----
# `notes` are facilitator notes; the cards, links and the table are what the screen shows.
# Screen o0 (Start here) sets the scene: the outcome, the customer, the eight steps and the links to keep.
# Screen o1 defines the terms every run needs, then shows this laptop against the target platform.
# Every other term is defined in a few words in the beat that first uses it.
# The stand-in rows shorten docs/platform-landing.md section 1 (gateway, networks, models, teams, replicas) and keep its "confirm" markers.
STANDIN_HEAD = ("Piece", "On this laptop", "On the private AI platform", "What changes")
STANDIN = [
    ("Gateway", "LiteLLM v1.113.5 in one container, set by a config file",
     "LiteLLM, installed by the platform team or bundled with the platform",
     "Same software. Whether the config file carries over: confirm."),
    ("Networks", "Docker networks: edge, models, tools",
     "Kubernetes network policy; Kubernetes runs containers across many servers. Confirm.",
     "Different: isolation moves to the cluster's rules."),
    ("Models", "Ollama on the laptop's processor (CPU)",
     "A model-serving layer on GPUs, processors built for AI",
     "Different: three settings change: the server address, the model string and the credential."),
    ("Teams", "scripts/seed.py: three teams with keys, budgets and limits",
     "Platform projects map to LiteLLM teams: confirm. Which sign-in groups map to which project: confirm.",
     "Different: teams come from platform projects, not a script."),
    ("Replicas", "One copy (replica) of the gateway",
     "Several copies. How many: confirm.",
     "Different: per-minute counters need a store all the copies share."),
]
STANDIN_FOOT = ("Full table: docs/platform-landing.md. "
                "confirm = check against ROIC's own platform build.")

# The Start here screen: what to keep, and a summary card. Paths under /files/ are served by the console from this repo.
START = {
    "links": [
        ("Start page: every command, the diagram, what is in the repo", "/start"),
        ("Lab guide: build it step by step", "/files/LAB-GUIDE.md"),
        ("Learning log and sources", "/files/RESOURCES.md"),
        ("Platform landing plan and the infra lead's decisions", "/files/platform-landing.md"),
        ("LiteLLM Admin UI", "http://127.0.0.1:4000/ui"),
        ("Langfuse traces", "http://127.0.0.1:3000"),
        ("Open WebUI chat, after make webui", "http://127.0.0.1:3001"),
    ],
    "summary": [
        ("What it proves", "One LiteLLM gateway enforces team rights, tool grants and PII guardrails, records the cost of every call, and 28 tests check it live."),
        ("What carries to the platform", "The same LiteLLM software and its features: team keys, tool grants, guardrails and spend records."),
        ("What to confirm", "Each item marked confirm, against ROIC's platform build; the landing plan lists the infra lead's twelve decisions."),
        ("Run it yourself", "make check, make models, make up, make seed, make test (light mode: make check LITE=1, make models, make up LITE=1, make seed, make test)."),
    ],
    "read": [
        ("Config", "the rules file the platform reads"),
        ("Before you run", "what the command does, and what to watch"),
        ("Command and output", "the real command, the real output"),
        ("▶ Proof line", "green: allowed · red: blocked"),
        ("You just saw", "what it proves, then the boundary"),
    ],
}
ORIENTATION = [
    {"id": "o0", "title": "Start here", "kind": "start",
     "notes": ["Screen: the outcome, the eight steps (need, owner, need tag), how to read a run, links to keep.",
               "ROIC is a fictional customer with three teams.",
               "Document links are repo files served by the console under /files/."],
     "cards": [], "table": False},
    {"id": "o1", "title": "Key terms, then this laptop against the platform",
     # notes: facilitator notes. cards: the technical definitions (on screen).
     "notes": ["Cards: gateway, virtual key, model alias, agent and MCP, the ▶ proof line, $GW and the key variables.",
               "Table: laptop vs platform, rows from docs/platform-landing.md section 1; each 'confirm' item needs ROIC's platform build.",
               "Later terms are defined at first use in the before line of the beat (Terms table below)."],
     "cards": [("Gateway · LiteLLM", "An OpenAI-compatible proxy in front of model and tool endpoints. It authenticates virtual keys, "
                                     "enforces per-team model, tool and rate policy, runs guardrails, and logs spend per call. LiteLLM is the open-source proxy used here."),
               ("Virtual key", "A gateway-issued API key, sent as a Bearer token and bound to a team. The team's policy sets allowed models, tools, "
                               "budget and rate limits. Endpoint credentials stay in the gateway."),
               ("Model alias", "A model_name in the gateway config, routed to a deployment: model string plus api_base. "
                               "Clients call the alias, so the backend can change without client changes."),
               ("Agent · MCP", "Agent: an application that runs a model in a loop, executes the tool calls the model returns, and feeds the results back until the model returns a final answer; it then waits for the next task. "
                               "MCP (Model Context Protocol): an open, JSON-RPC-based protocol that exposes tools to agents; here the gateway fronts the MCP servers and filters tools per key."),
               ("▶ Proof line", "The output line that matches the run's proof pattern, marked ▶: green when the call was allowed, red when it was blocked or a check failed. "
                               "Its source is a system record (HTTP response, spend log, network probe or test result), never model output."),
               ("$GW · $…_KEY", "$GW is the gateway's base URL, http://127.0.0.1:4000. $…_KEY variables hold virtual keys loaded from clients/keys.env; "
                               "they are never printed. Run ids like 1b are stable; ✂ marks optional runs.")],
     "table": True},
]

# Each term is defined once, in plain words, at first use on the main path. (term, plain words, where it is first used)
TERMS = [
    ("ROIC", "the customer in this example, a fictional company with three teams", "orientation"),
    ("gateway", "one front door between ROIC's teams and its AI models; it checks, prices and records each call", "orientation"),
    ("LiteLLM, open source", "the gateway software running here; its code is public", "orientation"),
    ("key, API key", "a team's pass: it tells the gateway which team is calling; the gateway's messages say API key", "orientation"),
    ("model name", "ROIC's own label for a model, like roic-fast; the model behind it can change", "orientation"),
    ("agent, tool", "a program that runs a model in a loop: when the model asks for a tool, the agent runs it and hands back the result, until the model gives its final answer", "orientation"),
    ("MCP", "the standard plug between an agent and its tools", "orientation"),
    ("config", "the rules file the platform reads; shown with every run", "orientation"),
    ("proof line (▶)", "the green output line that proves the run; it comes from the system itself (gateway reply or log, network, tests), never from what a model wrote", "orientation"),
    ("$GW", "the gateway's address", "orientation"),
    ("$…_KEY", "a team's key, loaded from a file and never shown", "orientation"),
    ("private AI platform", "the customer's target platform: a Kubernetes-based, on-premises AI platform", "orientation"),
    ("run id", "each run's short id, like 1b; optional runs are marked ✂", "orientation screen"),
    ("Kubernetes, cluster", "the software that runs containers across a group of servers (a cluster)", "orientation table"),
    ("model-serving layer", "the platform software that serves models on GPUs", "orientation table"),
    ("GPU, CPU", "processors built for AI work; the laptop's ordinary processor", "orientation table"),
    ("platform project", "the platform's own grouping of users and their work (confirm)", "orientation table, if asked"),
    ("replica", "one copy of the gateway", "orientation table"),
    ("HTTP 200 / 403 / 429 / 400", "the web's codes for OK / not allowed / too many requests / rejected request", "0a, 2b, 2d, 4a"),
    ("container", "a small isolated program", "0a"),
    ("headers", "labels a server adds to its reply", "1b"),
    ("Apache-2.0", "an open-source license that allows commercial use", "0a, if asked"),
    ("Docker", "the software that runs the containers on this laptop", "0a; orientation table"),
    ("Langfuse, trace", "the tool that keeps a trace, a step-by-step record, of each call", "0a"),
    ("inference", "a model answering a call", "Step 1 opening"),
    ("URL", "a web address", "Step 1 opening"),
    ("prompt", "the question or text sent to a model", "1b"),
    ("token", "the unit of text a model reads and writes", "1b"),
    ("rate card", "a price list per model", "1b"),
    ("embedding model", "a model that turns text into numbers", "2b"),
    ("spend log", "the gateway's record of every call and its cost", "5a"),
    ("SSN", "social security number", "4a"),
    ("guardrail", "a check the gateway runs on every prompt", "4a"),
    ("PII", "personal data", "4a"),
    ("mask", "replace sensitive text with a placeholder, like [EMAIL_REDACTED], before the model gets it", "4b"),
    ("IBAN", "a bank account number", "4c"),
    ("regex", "a text pattern", "4c"),
    ("showback", "a report of who used what and what it cost", "5a"),
    ("exit code", "the signal a script sends when it ends; nonzero means something failed", "5a"),
]

BREAK, REPAIR = "7a", "7b"   # the paired beats that change the platform; the session ends on REPAIR

BEATS = {b["id"]: dict(b, step=s) for s in STEPS for b in s["beats"]}
ORDER = [b["id"] for s in STEPS for b in s["beats"]]
PATH = [b for b in ORDER if not BEATS[b].get("cut")]   # the main path: every beat that is not optional


# The opening and closing screens of the workshop console: shown before Start here and after the last main-path beat.
BOOKENDS = {
    "open": {"kicker": "ROIC", "title": "LiteLLM workshop", "sub": "One governed gateway for ROIC's AI teams",
             "chips": ["Governance", "Security and compliance", "Tokenomics"], "live": "Live, on one laptop"},
    "close": {"kicker": "ROIC · LiteLLM workshop", "title": "Requirement → proof",
              "rows": [["R1 Local, one entry point", "A team machine cannot reach the model or ticket server; only the gateway answers"], ["R2 Different consumers", "App dev refused the reasoning model (403, with reason); data science allowed"], ["R3 Agent tools", "Ops sees the ticket tools, app dev only docs; each tool call priced"], ["R4 Security and compliance", "SSN blocked with the named pattern; email stored as [EMAIL_REDACTED]"], ["R5 Tokenomics", "Spend by team, model and tool; every row reconciles to the rate card"], ["R6 Enablement", "Clean rebuild passes make test"]],
              "keep": "This repo · LAB-GUIDE.md, the lab guide · Reading path: README → LAB-GUIDE → docs/limits.md → docs/platform-landing.md",
              "next": "Platform landing questions: docs/platform-landing.md, section 2. First: identity mapping, which IdP group lands in which team."},
}
