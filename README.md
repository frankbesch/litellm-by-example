# LiteLLM by example: one governed AI gateway, on a laptop

A mid-size enterprise has teams on different models and no unified gateway. Each team calls its own endpoints, with its own keys and no shared view of cost or risk. This repo shows the fix with open-source LiteLLM: one governed entry point for every model and internal tool, with per-team access, limits, safety filters and cost tracking.

The example company is ROIC, Inc., a fictional firm with three teams: data science, operations automation and application development.

Everything runs on one laptop with Docker. No GPU, no cloud account, no license key.

## Two tracks

| Track | What you do | Start |
|---|---|---|
| [iac-workshop/](iac-workshop/) | Build it as code: Docker Compose, a LiteLLM config, seed scripts, and 28 automatic checks that exit nonzero on any failure. An eight-step workshop walks each control with a live proof. | [README](iac-workshop/README.md), then [LAB-GUIDE](iac-workshop/LAB-GUIDE.md) |
| [ui-walkthrough/](ui-walkthrough/) | Do the same six needs by clicking through the LiteLLM Admin UI, on the same running lab. | [WALKTHROUGH](ui-walkthrough/WALKTHROUGH.md) |

## What the lab covers

1. **One entry point.** LiteLLM in front of three local Ollama models and three MCP tool servers. Teams cannot reach the model or tool servers directly.
2. **Teams and keys.** Each team gets its own models, budget, rate limits and tools.
3. **Agentic tools.** MCP tools granted per team and priced per call.
4. **Safety filters.** PII blocking and masking, response checks, prompt-injection filtering, tool-argument checks, and an optional Presidio guardrail.
5. **Cost.** An assumed internal rate card, spend per team, key, model and tool, and Langfuse traces.
6. **Enablement.** Every control is a file or a script you can rerun.

## Quick start

Needs Docker with 6 CPUs and 14 GB of memory (11 GB in light mode with `LITE=1`), about 10 GB of disk, and `make`, `python3` 3.10+, `curl`, `jq` and `openssl`.

```bash
git clone https://github.com/frankbesch/litellm-by-example.git
cd litellm-by-example/iac-workshop
make check    # tools, Docker size, disk, free ports; downloads nothing
make models   # once: three local models, about 4.3 GB
make up       # start the stack; ends with READY
make seed     # three teams and their keys
make test     # ends in ALL CHECKS PASSED
```

`make start` opens a start page with every command. `make console` walks the workshop in the browser. `make down` stops the lab; `make uninstall` removes everything.

## Scope

A laptop lab with synthetic data, not a production platform. Prices are assumptions, not vendor prices. [iac-workshop/docs/limits.md](iac-workshop/docs/limits.md) lists what was measured and what was not.

## License

[MIT](LICENSE). The models the lab downloads are Apache 2.0.
