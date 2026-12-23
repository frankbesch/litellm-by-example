# LiteLLM by example: one governed AI gateway, on a laptop

A mid-size enterprise has teams on different models and no unified gateway. Each team wires its own endpoints and keys. Nobody can say who may call what, what reaches a model, or what it all costs.

This repo builds one answer with open-source [LiteLLM](https://github.com/BerriAI/litellm): one front door for every model and internal tool. Each team gets its own rights and limits. Pattern filters block or mask common kinds of sensitive data before a model sees them. Model and tool use is priced per team. Then 28 automatic checks test the main controls on the running lab. Give one team a model it should not have, and two of those checks fail.

Everything runs on one laptop with Docker. No GPU, no cloud account, no license key. It is a lab with made-up data, not a production platform: see [what this proves, and what it does not](#what-this-proves-and-what-it-does-not).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/before-after-dark.svg">
  <img alt="Without a gateway, each team wires its own model and tool endpoints. With LiteLLM, every call goes through one gateway that holds keys, budgets, guardrails, tool grants and cost." src="docs/figures/before-after-light.svg">
</picture>

The example company is ROIC, Inc., a fictional firm with three teams: data science, operations automation and application development.

## What runs on your laptop

One LiteLLM gateway joins four Docker networks. Team machines sit on the edge network. The models and the tool servers sit on internal networks with no route from a team machine, so a team machine can reach them only through the gateway. The edge network itself is not cut off from the internet. One client container stands in for all three teams' machines. Postgres keeps keys, teams and spend; Langfuse keeps traces.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="iac-workshop/docs/diagrams/lab-dark.svg">
  <img alt="Architecture: team machine and Open WebUI on the edge network call the LiteLLM gateway with a key. The gateway calls Ollama and an optional Presidio PII check on the models network, three MCP tool servers on the tools network, and writes spend to Postgres and traces to Langfuse." src="iac-workshop/docs/diagrams/lab-light.svg">
</picture>

| Piece | What it is here |
|---|---|
| Gateway | LiteLLM v1.113.5, open source, pinned by image digest |
| Models | Three Apache 2.0 models on CPU through Ollama: `qwen3:4b-instruct`, `granite3.3:2b`, `nomic-embed-text`. Teams see four names, because Granite is offered through two kinds of endpoint |
| Tools | Three small MCP (Model Context Protocol) servers: docs, tickets, status. Team machines reach them only through the gateway |
| Guardrails | LiteLLM's content filter, which matches patterns. Prompts: block SSNs, card numbers, AWS and API keys, compact IBANs and two categories of prompt injection; mask emails and US phone numbers. Replies: mask SSNs and card numbers. Tool arguments: block SSNs and card numbers. Presidio, for names and places, is optional and off by default. |
| Records | Postgres for keys, budgets and spend; Langfuse for traces |

The interactive versions of the architecture and request diagrams are [lab.html](iac-workshop/docs/diagrams/lab.html) and [request.html](iac-workshop/docs/diagrams/request.html). Download one and open it in a browser for motion, focus and export. Both were made with Archify from [lab.json](iac-workshop/docs/diagrams/lab.json) and [request.json](iac-workshop/docs/diagrams/request.json), in Quoin v3 colors.

## One request, step by step

The diagram shows a typical chat call. The gateway asks who is calling, what may go in, and what may come out, then records who pays. A refused call never reaches a model and is charged nothing.

Tool calls use the gateway's MCP endpoints instead. The gateway checks the team's grant, filters the arguments and charges a price per call. It does not filter what the tool sends back.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="iac-workshop/docs/diagrams/request-dark.svg">
  <img alt="Sequence: the team app sends a request with its virtual key. The gateway checks the key's team, models, budget and rate limit, runs the pre-call guardrails, calls the model with the masked prompt, runs the post-call check, returns the reply, then writes spend to Postgres and a trace to Langfuse." src="iac-workshop/docs/diagrams/request-light.svg">
</picture>

| Refusal | What the caller gets | Where it happens |
|---|---|---|
| No key | 401 | Key check |
| Model not allowed for the team | 403 | Key check |
| Over the team's requests per minute | 429 | Rate limit |
| Over the key's or team's budget | 422 in the saved run | Budget check |
| Prompt that matches a blocked pattern: SSN, card number, prompt injection | 400 | Pre-call guardrail |
| Tool not granted to the team | 403 on the tool server's endpoint; "not allowed to call this tool" on a direct call | MCP gateway |

## Three teams, three contracts

[`scripts/seed.py`](iac-workshop/scripts/seed.py) creates each team with a LiteLLM team and a virtual key. The key gets the same models and tools as its team, and its calls count against the team's budget and rate limits. Change a number, rerun `make seed`, and the gateway enforces the new contract. `make seed` also replaces every team's key, so load the new ones: `set -a; . clients/keys.env; set +a`.

A budget is a soft cap. Spend is written a few seconds after each call, so calls made at the same moment can overshoot. In one measurement, a budget worth about 5 calls let 14 of 50 parallel calls through ([limits.md](iac-workshop/docs/limits.md)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/teams-dark.svg">
  <img alt="data-science: four model names, $5 per 30 days, 60 requests per minute, docs tool server. ops-automation: two model names, $2, 30 requests per minute, docs, tickets and status tool servers. app-dev: two model names, $1, 3 requests per minute, docs tool server." src="docs/figures/teams-light.svg">
</picture>

Prices are an assumed internal rate card in [`litellm/config.yaml`](iac-workshop/litellm/config.yaml), since local models have no list price. [docs/showback.md](iac-workshop/docs/showback.md) explains the method and how to replace it with real costs.

## The workshop

Eight steps. Seven run commands against the live lab and show the line that proves each one worked. Step 6 is a plan: it prints how four laptop pieces would map to a Kubernetes platform. `make console` walks them in the browser; [LAB-GUIDE.md](iac-workshop/LAB-GUIDE.md) has the same steps as text, plus exercises.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/steps-dark.svg">
  <img alt="Eight steps: 0 start the platform, 1 one URL and local models only, 2 different teams and rights, 3 agent tools controlled and counted, 4 compliance block mask check, 5 who used what and what it cost, 6 from laptop to private platform, 7 break it and watch the tests catch it." src="docs/figures/steps-light.svg">
</picture>

## The proof

`make test` runs 22 checks from the team container and 6 auditor checks. Four auditor checks read the gateway's spend records, one reads a Langfuse trace, and one reads a team's settings. Light mode has no Langfuse, so it skips the trace check and runs 27. The command prints `ALL CHECKS PASSED` or exits nonzero.

The picture shows a run from a fresh clone on macOS, with LiteLLM v1.106.6: [log](iac-workshop/results/2026-12-14/gates-152042.log). The same 28 checks pass on v1.113.5: [log](iac-workshop/results/2026-12-17/gates-090026.log).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/checks-dark.svg">
  <img alt="28 of 28 checks pass on a fresh clone on 2026-12-14: G1 one entry point 6, G2 team rights 3, G3 agent tools 5, G4 compliance 6, G5 budgets 2, auditor 6." src="docs/figures/checks-light.svg">
</picture>

Step 7 shows that the checks can fail. It gives app-dev a model it should not have, and exactly two checks fail: the call that should be refused, and the team's settings. Saved runs from 2026-11-20: [broken](iac-workshop/results/2026-11-20/gates-081442.log), then [restored](iac-workshop/results/2026-11-20/gates-081617.log).

```bash
make step-7a   # grant app-dev the model, run the checks: two FAIL lines
make step-7b   # take it back, run them again: ALL CHECKS PASSED
```

## What this proves, and what it does not

**The saved checks show, on one laptop with made-up data:**

- The team container cannot connect to the model server or the ticket server directly.
- The gateway refuses a call with no key, a model or tool the team was not granted, and calls over a rate limit or budget.
- In one example each, it blocks an SSN, a card number and an injection attempt in a prompt, and an SSN in a tool call. The gateway's own record shows an email masked in the stored prompt, and the caller gets a reply with the card number masked.
- The recorded charge matches the price list for one model call and one tool call.

**They do not show:**

- **That all sensitive data is caught.** The filters match formats. The workshop shows an IBAN typed with spaces getting through. Tool results are not filtered, so an agent can see an SSN that a tool returns.
- **That prompt injection is stopped.** The filter matches known phrases. In an optional, experimental scan with NVIDIA garak, it blocked 0 of 25 attacks: `make garak` ([log](iac-workshop/results/2026-12-23/garak.log)).
- **That blocked means not stored.** A prompt the filters block never reaches a model, but the gateway keeps it unmasked in its spend log and sends it to Langfuse when Langfuse is running. Anyone with the same team key can read it back from the gateway (`/spend/logs`). Use made-up data only.
- **Every rule in the config.** `make test` has no check for phone masking, the AWS key, API key and IBAN blocks, token limits, or direct access to the docs and status servers. Workshop step 4c tests the IBAN block.
- **That one team's machine is separate from another's.** One container holds all three teams' keys. The checks test what a key allows.
- **Production behavior.** Several gateway copies, failover and company sign-in were not tested.

[docs/limits.md](iac-workshop/docs/limits.md) has the one-off measurements, how each was taken, and what to do about it. Their raw output was not kept.

## Quick start

Needs Docker with Compose v2 and 14 GB of memory, about 10 GB of disk, and `make`, `python3` 3.10+, `curl`, `jq` and `openssl`. Six CPUs are recommended; fewer work, but slower. You need the internet once, for the downloads. On a Mac with Colima, clone under your home folder so Colima can see the files. On Windows, use WSL2: [steps](iac-workshop/README.md#prerequisites).

With 11 GB of memory, use light mode: `make check LITE=1` and `make up LITE=1`. It leaves out Langfuse.

```bash
git clone https://github.com/frankbesch/litellm-by-example.git
cd litellm-by-example/iac-workshop
make check    # tools, Docker size, disk, free ports; downloads nothing
make models   # once: three local models, about 4.3 GB
make up       # start the stack; ends with READY
make seed     # three teams and their keys
make test     # prints ALL CHECKS PASSED
```

`make start` opens a start page with the main commands. `make doctor` names what is wrong and what to try first. `make down` stops the lab and keeps its data. `make uninstall` removes the containers, data, models and images; the repo folder and its logs stay.

## Two tracks

| Track | What you do | Start |
|---|---|---|
| [iac-workshop/](iac-workshop/) | Build it as code: Compose, a LiteLLM config, seed scripts, the 28 checks and the eight-step workshop. | [README](iac-workshop/README.md), then [LAB-GUIDE](iac-workshop/LAB-GUIDE.md) |
| [ui-walkthrough/](ui-walkthrough/) | See and set the same kinds of controls by clicking through the LiteLLM Admin UI, on the same running lab. | [WALKTHROUGH](ui-walkthrough/WALKTHROUGH.md) |

## Scope

A laptop lab with synthetic data, not a production platform. [docs/platform-landing.md](iac-workshop/docs/platform-landing.md) maps each laptop piece to a Kubernetes-based private AI platform. [docs/edition.md](iac-workshop/docs/edition.md) shows that nothing here needs an Enterprise license.

The figures in `docs/figures/` are generated by [`build_figures.py`](docs/figures/build_figures.py) from the Quoin v3 color tokens in [`quoin_tokens.json`](docs/figures/quoin_tokens.json). [`quoin_svg.py`](docs/figures/quoin_svg.py) flattens the diagram exports to those tokens, then checks the hex colors and text contrast in all twelve pictures. It does not check `color(srgb …)` values, which the two architecture pictures contain.

## License

[MIT](LICENSE). The models the lab downloads are Apache 2.0.
