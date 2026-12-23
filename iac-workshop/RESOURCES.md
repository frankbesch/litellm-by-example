# Learning log

What I read, what each source taught me, what I got wrong first, and the choices I made.

I built this with Claude Code and Codex as coding partners.

## What I read

| Source | What I took from it |
|---|---|
| [LiteLLM v1.106.6](https://github.com/BerriAI/litellm/releases/tag/v1.106.6) source | Exact config keys, e.g. `mcp_info.mcp_server_cost_info.default_cost_per_query` and `object_permission.mcp_servers`, which takes server IDs, not names. |
| LiteLLM's [Ollama provider](https://github.com/BerriAI/litellm/tree/v1.106.6/litellm/llms/ollama) | `reasoning_effort: none` maps to Ollama `think: false`. |
| LiteLLM [content filter](https://docs.litellm.ai/docs/proxy/guardrails/litellm_content_filter) docs and source | The prebuilt IBAN pattern misses spaced IBANs. Beat 4c shows it; lab exercise 5 adds a custom pattern. |
| LiteLLM docs: [MCP](https://docs.litellm.ai/docs/mcp), [config](https://docs.litellm.ai/docs/proxy/configs), [keys](https://docs.litellm.ai/docs/proxy/virtual_keys), [users](https://docs.litellm.ai/docs/proxy/users), [team budgets](https://docs.litellm.ai/docs/proxy/team_budgets), [cost tracking](https://docs.litellm.ai/docs/proxy/cost_tracking), [guardrails](https://docs.litellm.ai/docs/proxy/guardrails/quick_start), [PII masking](https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2), [logging](https://docs.litellm.ai/docs/proxy/logging), [health](https://docs.litellm.ai/docs/proxy/health), [production](https://docs.litellm.ai/docs/proxy/prod), [spend log deletion](https://docs.litellm.ai/docs/proxy/spend_logs_deletion) | Each workshop step links the page it uses. |
| LiteLLM `/health/license` and its premium gates | Everything here runs on the community edition ([docs/edition.md](docs/edition.md)). |
| Ollama's [OpenAI-compatible API](https://docs.ollama.com/api/openai-compatibility) | One Ollama server behind two provider types (`ollama_chat/` and `openai/`); spend still reconciles. |
| Ollama library: [qwen3](https://ollama.com/library/qwen3), [granite3.3](https://ollama.com/library/granite3.3), [nomic-embed-text](https://ollama.com/library/nomic-embed-text) | `qwen3:4b` is the thinking variant; I needed `qwen3:4b-instruct`. |
| Model cards: [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), [Granite 3.3 2B](https://huggingface.co/ibm-granite/granite-3.3-2b-instruct), [nomic-embed-text v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5), [Qwen2.5-3B](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct) | The three models I use are Apache 2.0. Qwen2.5-3B is research-only, so I dropped it. |
| [FastMCP](https://gofastmcp.com) 4.2.10 | The three tool servers, about ten lines per tool. |
| Langfuse [Docker Compose self-hosting](https://langfuse.com/self-hosting/deployment/docker-compose) | The laptop setup in `langfuse.yml`. |
| [Open WebUI docs](https://docs.openwebui.com/) | `ENABLE_FORWARD_USER_INFO_HEADERS` plus LiteLLM's `user_header_name`, for per-user spend (beat 5b). |
| [Colima](https://github.com/abiosoft/colima) | The macOS runtime; the full stack needs a 14 GB VM. |
| My [governed-agent-lab](https://github.com/frankbesch/governed-agent-lab) | Gate-first: write the check, then the control. |
| Archify | The diagram is generated from `compose.yaml` and `litellm/config.yaml` ([docs/diagrams/lab.html](docs/diagrams/lab.html)). |

## What I got wrong first

- `think: false` didn't stop `qwen3:4b` from reasoning. I switched to the instruct variant.
- I expected a budget refusal to return 400 or 429. LiteLLM returns 422.
- I expected spend to show at once. It is written in batches, a few seconds later.
- One injection category didn't catch "ignore previous instructions". It also needs `prompt_injection_system_prompt`.
- My first garak scan reported a 100% attack success rate. It had scored 5 of 25 prompts: Ollama refused the rest, because garak sends a zero penalty. `make garak` now fails if any prompt is lost.
- Tripping app-dev's own rate limit in the demo stalled its next call about 60 s (the SDK retries the 429). The demo now uses a throwaway team.
- Ollama unloads models after 5 idle minutes: 13.8 s cold versus under half a second warm. The preflight sets keep-alive to 2 h.
- A blocked prompt never reaches a model, but the gateway still logs it raw as a failure. The lab guide says so.
- `${APP_DEV_KEY:?}` in compose broke `make up` on a fresh clone. Fixed with `${APP_DEV_KEY:-}` and a check in `make webui`.

## Choices I made

- Small Apache 2.0 models on CPU through Ollama, so the lab runs on one laptop with no license question.
- Open-source LiteLLM only.
- The agent runs client-side and calls tools through the MCP gateway, so each step is visible and every call is still granted and priced.
- Docker networks stand in for network policy. On a private AI platform that is a question for ROIC's infrastructure lead ([docs/platform-landing.md](docs/platform-landing.md)).
- An internal rate card, since local models have no price. Not vendor or platform prices ([docs/showback.md](docs/showback.md)).

## Still open

- Which LiteLLM version the customer's platform runs.
