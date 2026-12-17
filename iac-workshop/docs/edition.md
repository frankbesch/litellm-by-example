# Which LiteLLM edition this needs: open source only

**Verdict: everything in this workshop runs on open-source LiteLLM (v1.113.5, MIT). No feature here needs an Enterprise license.** All 28 checks passed on v1.113.5 with no license key on 2026-12-17 ([log](../results/2026-12-17/gates-075057.log), [license status and image](../results/2026-12-17/versions.txt)). The three checks below were made on v1.106.6 on 2026-11-10:

1. **The running proxy says so.** `GET /health/license` returns `"has_license": false, "license_type": "community"`, and the gateway log has no premium or enterprise warnings.
2. **The source gates.** Read inside the container image: none of the features below passes through a `premium_user` check.
3. **The tests pass on that proxy.** `make test`: 28 of 28 checks.

| Used here | Edition | Enterprise neighbour we do NOT use |
|---|---|---|
| Virtual keys, teams, allowed models per team and key | Open source | Team admins; tags on keys; `model_max_budget` |
| Team and key budgets (`max_budget`, `budget_duration`) | Open source | Tag budgets |
| Rate limits (`rpm_limit`, `tpm_limit`) | Open source | |
| MCP gateway, per-team tool grants, `allow_all_keys: false`, price per tool call | Open source | MCP JWT auth |
| `litellm_content_filter` guardrails, `default_on`, modes `pre_call`, `post_call`, `pre_mcp_call` | Open source | Per-key or per-team guardrail and policy settings; Llama Guard, moderation APIs and other premium guardrails |
| Spend logs, `store_prompts_in_spend_logs`, `user_header_name` (per-person spend) | Open source | `/spend/report` endpoints |
| Request tags (`metadata.tags`, `x-litellm-tags`) | Open source | Tags on keys or teams |
| Langfuse callbacks | Open source | GCS, Azure storage loggers |
| Admin UI, username and password | Open source | SSO for more than 5 users |

**Enterprise features a hybrid private-platform design usually asks for.** The lab uses none of them. Each has a license check in the v1.106.6 source (read 2026-11-16 in the same image; paths inside the `litellm` package).

| Feature | License check |
|---|---|
| JWT auth (`enable_jwt_auth`) | `proxy/auth/user_api_key_auth.py` line 1714: "JWT Auth is an enterprise only feature" |
| SCIM v2 provisioning | `proxy/management_endpoints/scim/scim_v2.py` line 274: the router depends on `premium_user_check` |
| Audit logs of admin changes | `proxy/management_helpers/audit_logs.py` lines 214-217: nothing is written unless `premium_user` is true |
| Secret managers: HashiCorp Vault, Google Secret Manager, CyberArk, AWS KMS v2 | `secret_managers/hashicorp_secret_manager.py` line 123; `google_secret_manager.py` line 28; `cyberark_secret_manager.py` line 61; `aws_secret_manager.py` line 73 |
| IP allowlist (`allowed_ips`) | `proxy/proxy_server.py` line 7086: "allowed_ips is an Enterprise Feature" |
| Regenerating a virtual key | `proxy/management_endpoints/key_management_endpoints.py` line 5901: "Regenerating Virtual Keys is an Enterprise feature" |
Read any of these lines yourself, for example: `docker run --rm --entrypoint sed docker.litellm.ai/berriai/litellm:v1.106.6 -n '1714p' /app/.venv/lib/python3.13/site-packages/litellm/proxy/auth/user_api_key_auth.py`.

**Where the gates are** (paths inside the `litellm` package of image `docker.litellm.ai/berriai/litellm:v1.106.6`): tags on keys `proxy/management_endpoints/key_management_endpoints.py` ("Only premium users can add tags to keys"); team admins `proxy/management_endpoints/team_endpoints.py`; tag budgets `router_strategy/budget_limiter.py` ("Tag budgets are an Enterprise only feature"); `/spend/report` `proxy/spend_tracking/spend_management_endpoints.py`; SSO beyond 5 users `proxy/management_endpoints/ui_sso.py`; the premium key and team metadata fields (`guardrails`, `policies`, `tags`, `disable_global_guardrails`, ...) `proxy/_types.py`, list `LiteLLM_ManagementEndpoint_MetadataFields_Premium`. Find each with `grep -rn premium_user` in the container.

**Can a caller switch a guardrail off?** Not from a request. On 2026-11-10 an SSN prompt was sent with five opt-out attempts: `metadata.disable_global_guardrails: true`, top-level `disable_global_guardrails: true`, `guardrails: []`, `guardrails: {"pii-block": false}`, and the same under `metadata`. All five were refused with `Content blocked: us_ssn pattern detected`. In the source, a `default_on` guardrail is skipped only when the key's or team's admin metadata sets `disable_global_guardrails` (`integrations/custom_guardrail.py`, `should_run_guardrail`), and that field is on the Enterprise list above. So "always on" here means: on for every request, unless an admin with a license turns it off for a key or team.

**Wording rule for ROIC.** Say "always-on global guardrails" and "request tags". Do not promise per-team guardrails or tag budgets: those need a license.

**Not verified page by page:** the Admin UI's tabs. Some tabs may show Enterprise banners. The workshop beats use the API and scripts, not the Admin UI.
