# LiteLLM by example: one governed AI gateway, on a laptop

A mid-size enterprise has teams on different models and no unified gateway. Each team wires its own endpoints and keys. Nobody can say who may call what, what reaches a model, or what it all costs.

This repo builds the fix with open-source [LiteLLM](https://github.com/BerriAI/litellm): one front door for every model and internal tool. Each team gets its own rights and limits, sensitive data is stopped at the door, and every call is priced. Then 28 automatic checks prove each control live, and fail when you break one on purpose.

Everything runs on one laptop with Docker. No GPU, no cloud account, no license key.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/before-after-dark.svg">
  <img alt="Without a gateway, each team wires its own model and tool endpoints. With LiteLLM, every call goes through one gateway that holds keys, budgets, guardrails, tool grants and cost." src="docs/figures/before-after-light.svg">
</picture>

The example company is ROIC, Inc., a fictional firm with three teams: data science, operations automation and application development.

## What runs on your laptop

One LiteLLM gateway joins four Docker networks. Team machines sit on the edge network and can reach only the gateway. The models and the tool servers sit on internal networks with no route from a team machine, so the gateway is the only way in. Postgres keeps keys, teams and spend; Langfuse keeps traces.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="iac-workshop/docs/diagrams/lab-dark.svg">
  <img alt="Architecture: team machine and Open WebUI on the edge network call the LiteLLM gateway with a key. The gateway calls Ollama and an optional Presidio PII check on the models network, three MCP tool servers on the tools network, and writes spend to Postgres and traces to Langfuse." src="iac-workshop/docs/diagrams/lab-light.svg">
</picture>

| Piece | What it is here |
|---|---|
| Gateway | LiteLLM v1.106.6, open source, pinned by image digest |
| Models | Three Apache 2.0 models on CPU through Ollama: `qwen3:4b-instruct`, `granite3.3:2b`, `nomic-embed-text` |
| Tools | Three small MCP servers (docs, tickets, status), reachable only through the gateway |
| Guardrails | LiteLLM's content filter: block SSNs and card numbers, mask emails, check responses, stop prompt injection, check tool arguments. Optional Presidio for names and places. |
| Records | Postgres for keys, budgets and spend; Langfuse for traces |

The interactive versions of both diagrams are [lab.html](iac-workshop/docs/diagrams/lab.html) and [request.html](iac-workshop/docs/diagrams/request.html). Download one and open it in a browser for motion, focus and export. Both were made with Archify from [lab.json](iac-workshop/docs/diagrams/lab.json) and [request.json](iac-workshop/docs/diagrams/request.json), in Quoin v3 colours.

## One request, step by step

Every call takes the same path. The gateway asks who is calling, what may go in, and what may come out, then records who pays. A call refused at the door never reaches a model and costs nothing.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="iac-workshop/docs/diagrams/request-dark.svg">
  <img alt="Sequence: the team app sends a request with its virtual key. The gateway checks the key's team, models, budget and rate limit in Postgres, runs the pre-call guardrails, calls the model with the masked prompt, runs the post-call check, returns the reply, then writes spend to Postgres and a trace to Langfuse." src="iac-workshop/docs/diagrams/request-light.svg">
</picture>

| Refusal | Status | Where it happens |
|---|---|---|
| No key | 401 | Key check |
| Model not allowed for the team | 403 | Key check |
| Over the team's requests per minute | 429 | Rate limit |
| Over the key's or team's budget | 422 | Budget check |
| SSN, card number or prompt injection | 400 | Pre-call guardrail |
| Tool not granted to the team | refused | MCP gateway |

## Three teams, three contracts

[`scripts/seed.py`](iac-workshop/scripts/seed.py) creates each team with a LiteLLM team and a virtual key. The key can never exceed its team. Change a number, rerun `make seed`, and the gateway enforces the new contract.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/teams-dark.svg">
  <img alt="data-science: four models, $5 per 30 days, 60 requests per minute, docs tool. ops-automation: two models, $2, 30 requests per minute, docs, tickets and status tools. app-dev: two models, $1, 3 requests per minute, docs tool." src="docs/figures/teams-light.svg">
</picture>

Prices are an assumed internal rate card in [`litellm/config.yaml`](iac-workshop/litellm/config.yaml), since local models have no list price. [docs/showback.md](iac-workshop/docs/showback.md) explains the method and how to replace it with real costs.

## The workshop

Eight steps. Each runs a real command and shows the line that proves it worked. `make console` walks them in the browser; [LAB-GUIDE.md](iac-workshop/LAB-GUIDE.md) has the same steps as text, plus exercises.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/steps-dark.svg">
  <img alt="Eight steps: 0 start the platform, 1 one URL and local models only, 2 different teams and rights, 3 agent tools controlled and counted, 4 compliance block mask check, 5 who used what and what it cost, 6 from laptop to private platform, 7 break it and watch the tests catch it." src="docs/figures/steps-light.svg">
</picture>

## The proof

`make test` runs 22 checks from a team machine and 6 auditor checks that read the gateway's own spend and trace records. It ends in `ALL CHECKS PASSED` or exits nonzero. This run is from a fresh clone of this repo: [log](iac-workshop/results/2026-12-14/gates-152042.log).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/checks-dark.svg">
  <img alt="28 of 28 checks pass on a fresh clone on 2026-12-14: G1 one entry point 6, G2 team rights 3, G3 agent tools 5, G4 compliance 6, G5 budgets 2, auditor 6." src="docs/figures/checks-light.svg">
</picture>

Step 7 is the point: grant a team a model it should not have, run `make test`, and watch exactly the matching checks fail.

## Quick start

Needs Docker with 6 CPUs and 14 GB of memory (11 GB in light mode with `LITE=1`), about 10 GB of disk, and `make`, `python3` 3.10+, `curl`, `jq` and `openssl`. On a Mac with Colima, clone under your home folder so Colima can see the files.

```bash
git clone https://github.com/frankbesch/litellm-by-example.git
cd litellm-by-example/iac-workshop
make check    # tools, Docker size, disk, free ports; downloads nothing
make models   # once: three local models, about 4.3 GB
make up       # start the stack; ends with READY
make seed     # three teams and their keys
make test     # ends in ALL CHECKS PASSED
```

`make start` opens a start page with every command. `make doctor` names what is wrong and the command that fixes it. `make down` stops the lab; `make uninstall` removes everything.

## Two tracks

| Track | What you do | Start |
|---|---|---|
| [iac-workshop/](iac-workshop/) | Build it as code: Compose, a LiteLLM config, seed scripts, the 28 checks and the eight-step workshop. | [README](iac-workshop/README.md), then [LAB-GUIDE](iac-workshop/LAB-GUIDE.md) |
| [ui-walkthrough/](ui-walkthrough/) | Do the same six needs by clicking through the LiteLLM Admin UI, on the same running lab. | [WALKTHROUGH](ui-walkthrough/WALKTHROUGH.md) |

## Scope

A laptop lab with synthetic data, not a production platform. [docs/limits.md](iac-workshop/docs/limits.md) lists what was measured and what was not. [docs/platform-landing.md](iac-workshop/docs/platform-landing.md) maps each laptop piece to a Kubernetes-based private AI platform. [docs/edition.md](iac-workshop/docs/edition.md) shows that nothing here needs an Enterprise license.

The figures in `docs/figures/` are generated by [`build_figures.py`](docs/figures/build_figures.py) from the Quoin v3 colour tokens in [`quoin_tokens.json`](docs/figures/quoin_tokens.json). [`quoin_svg.py`](docs/figures/quoin_svg.py) flattens the diagram exports to those tokens and checks all twelve pictures: token colours only, text at 4.5:1 or better.

## License

[MIT](LICENSE). The models the lab downloads are Apache 2.0.
