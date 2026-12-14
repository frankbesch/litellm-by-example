# From this laptop to a private AI platform

**Status: 2026-11-13.** For ROIC's infrastructure lead and the platform team.

This lab runs on one laptop. It is not a production platform.
This page maps each lab piece to where it would land on a Kubernetes-based, on-premises private AI platform that serves models on GPUs and runs LiteLLM as its gateway. It lists what the infra lead must decide.

## How to read this page

Rows tagged **[lab]** come from this repo, or from LiteLLM v1.106.6 source read inside the running container. Anything platform-specific without that tag is a plan, not a measurement: confirm it against the customer's own platform release (section 3).

## 1. Laptop piece to platform landing spot

| Laptop piece | Platform equivalent | What changes | Who decides |
|---|---|---|---|
| Docker networks `edge`, `models` (internal), `tools` (internal) | Kubernetes namespaces, network policy, and ingress: confirm. | Isolation moves from Docker to cluster policy and firewalls. Clients reach LiteLLM at a URL like `https://litellm.<domain>`. | Infra lead |
| LiteLLM UI and API on `127.0.0.1:4000` | Ingress with authentication, for example oauth2-proxy in front of the UI. | Add an auth layer in front of the UI. Keep virtual keys on the API. | Infra lead, security |
| Ollama on CPU, three small Apache 2.0 models | A GPU model-serving layer with OpenAI-compatible endpoints: confirm. | Change `api_base`, the model string (often `openai/` plus the model name), and the API key. Agents need a tool-calling model and at least one free GPU. | Platform team, model owner |
| Assumed rate card in `config.yaml` | Input and output cost per 1M tokens, set per model in LiteLLM Model Settings. | Replace my assumed prices with ROIC's own: convert its internal cost per GPU-hour into per-million-token input and output prices, using throughput measured on ROIC's GPUs ([docs/showback.md, section 2](showback.md#2-the-rate-card-where-the-labs-prices-come-from-and-where-roics-should)). | Finance, platform team |
| LiteLLM container, v1.106.6, my `config.yaml` | LiteLLM installed by the platform team (for example as a Helm chart) or bundled with the platform: confirm. | If the platform bundles LiteLLM, config changes may be lost on upgrade, and my file-based config may not carry over: confirm. | Platform team |
| Postgres 16 container for keys, spend, budgets | A managed or operator-run Postgres holds keys, usage logs, and budgets: confirm. | HA, backup, and retention become platform questions. | Infra lead |
| Langfuse 4.63.0 (with its own ClickHouse, Redis, MinIO, Postgres) | Deployed as a Helm chart, as a customer-managed app: confirm. | Langfuse becomes a customer-imported app. Its version and support are the customer's. | Infra lead |
| `LITELLM_MASTER_KEY` and salt key in `.env` (git-ignored) | Secrets management. | Move keys out of plain values files into the cluster secret store: confirm. | Security |
| `scripts/seed.py`: three teams, keys, budgets, rate limits | Platform projects map to LiteLLM teams: confirm. Apps use the LiteLLM base URL and a virtual key. | Teams come from platform projects, not my script. Mapping IdP groups (SSO, OIDC) to projects: confirm. | Infra lead, IdP owner |
| `make models`: internet once, then offline | Image and model registry for a disconnected (air-gapped) site: confirm. | Mirror container images and model weights inside the site. | Infra lead |
| Three mock MCP servers (`docs`, `tickets`, `status`) | Real tools as MCP servers. | Register each as a custom MCP server: Streamable HTTP, API key auth, tool allowlist, default cost per call. | Tool owners, platform team |
| MCP access: `allow_all_keys: false`, granted per team | Grant per team or per virtual key, or toggle "Allow All LiteLLM Keys". | Keep the toggle off. Some tutorials turn it on for simplicity. | Security |
| Five `litellm_content_filter` guardrails, `default_on` | Same built-in filter. Modes `pre_call`, `post_call`, `pre_mcp_call`; actions BLOCK or MASK; "Always On". Some moderation features are Enterprise-only: confirm. | Rules may move from YAML to the UI or database (see the LiteLLM row above). Filters reduce leaks; they do not prevent them. | Security, compliance |
| One LiteLLM replica | Several replicas. | Rate-limit counters need shared state across replicas. LiteLLM v1.106.6 keeps them in Redis, set by `REDIS_URL` or `REDIS_HOST` and `REDIS_PORT` [lab: source grep]. This lab gives LiteLLM no Redis; the Redis here belongs to Langfuse. Two open-source settings decide what an outage does, and both are off by default in v1.106.6: `fail_closed_rate_limit_enforcement` (Redis unreachable: off serves on each replica's own counters, on refuses with HTTP 503) and `allow_requests_on_db_unavailable` (database unreachable: off refuses once a key's cached entry expires, under a minute in this lab; on serves). This lab measured the database case at its default ([limits.md](limits.md)). The Redis case is read in the source (`proxy/hooks/parallel_request_limiter_v3.py` line 127; `proxy/db/exception_handler.py` line 86), not run. Budget enforcement across replicas: verify in LiteLLM docs. Platform replica count: confirm. | Platform team |

## 2. Decisions for the infra lead

1. **Identity mapping.** Which platform project does each IdP group correspond to, and therefore which LiteLLM team?
2. **Network policy.** Which namespaces may reach model endpoints and MCP servers directly, if any?
3. **Ingress auth.** What sits in front of the LiteLLM UI and API URL?
4. **Secrets.** Where do the master key, salt key, model tokens, and MCP API keys live, and who rotates them?
5. **Master key holder.** Who holds it? It bypasses every team budget and grant.
6. **Registry mirroring.** How do images and model weights reach a disconnected site, and who approves each one?
7. **Spend DB.** What HA and backup cover the Postgres that holds keys, spend, and budgets?
8. **Log retention.** How long do spend logs and traces live, and where?
9. **Prompt storage.** This lab sets `store_prompts_in_spend_logs: true`. Good for audit: you see what the model got. Bad for privacy: prompts persist in Postgres. Masked fields stay masked; anything the filters miss is stored. Refused requests are stored too, unmasked, as failure rows (a blocked SSN is in the log). Decide per team.
10. **Langfuse content.** Traces hold full prompts and replies. Same trade-off, separate store, separate retention.
11. **Budget reset cadence.** The lab uses 30 days per team. Match the finance close, or use calendar months?
12. **Upgrade path.** Who reapplies gateway config after a platform upgrade, if changes are lost?

## 3. What I verified vs what to confirm

| Verified (lab or source text) | Confirm with the customer's platform release |
|---|---|
| Lab: a team container cannot reach models or tools except through the gateway (`make test`, G1). | Which Kubernetes network policies replace the Docker networks. |
| Lab: teams, keys, budgets, rate limits, and MCP grants work in LiteLLM v1.106.6. | The LiteLLM version the platform runs. |
| Lab: content filter modes and actions in this lab's config. | Which guardrail features the open-source edition limits. |
| Lab: MCP cost per tool call; spend shows under Usage. | Whether spend reports ROIC needs are Enterprise-only. |
| Lab: a model registers in LiteLLM with API base, key, and token prices (`roic-fast-openai`). | Which models and GPUs ROIC has. |
| Lab source: LiteLLM rate-limit counters use Redis across replicas. | Platform replica count, and whether Redis backs the platform's LiteLLM. |
| Not verified anywhere. | Langfuse version, support, and storage sizing. |
| Not verified anywhere. | Air-gapped install path for images and model weights. |
| Not verified anywhere. | IdP (SSO, OIDC) group sync into platform projects. |
| Not verified anywhere. | Secrets store, backup tooling, and log retention defaults. |
| Not verified anywhere. | Gateway patch path for security fixes. |
