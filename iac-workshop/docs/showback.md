# Showback: how ROIC prices, tracks and reviews AI usage

**For:** ROIC's Finance lead and platform owner. **Status:** workshop method. Every price in this lab is a placeholder.

## 1. What the gateway records, per call

Every call through LiteLLM writes one spend-log row:
- team, key, model or tool;
- input and output tokens;
- cost, split into input, output and tool usage;
- start and end time, and status;
- the guardrails that acted.

`scripts/showback.py` reads those rows. `scripts/lookup.py <call-id>` shows one row. Langfuse holds the same calls as traces, with model cost only. Tool-call cost lives only in LiteLLM's records, so showback reads LiteLLM.

## 2. The rate card: where the lab's prices come from, and where ROIC's should

The lab uses placeholder prices (`litellm/config.yaml`). They are not vendor or platform prices.

| Gateway name | Input, per 1M tokens | Output, per 1M tokens | Per call |
|---|---|---|---|
| roic-reasoning | $0.50 | $2.00 | — |
| roic-fast | $0.10 | $0.40 | — |
| roic-fast-openai | $0.10 | $0.40 | — |
| roic-embed | $0.02 | — | — |
| roic_tickets tool | — | — | $0.005 |
| roic_docs tool | — | — | $0.002 |
| roic_status tool | — | — | $0.001 |

`roic-fast-openai` is the same `granite3.3:2b` as `roic-fast`, reached through Ollama's OpenAI-compatible endpoint, so it carries the same assumed rate.

On owned infrastructure, tokens carry no list price. ROIC sets an internal rate. One defensible method:

```
internal rate per 1M tokens =
    (platform cost per hour  +  running cost per hour)
  / (tokens served each hour at ROIC's planned utilization)
  x 1,000,000
```

| Input | Who supplies it | Note |
|---|---|---|
| Platform cost per hour | Finance | Purchase or lease, amortized over the depreciation period |
| Running cost per hour | Facilities, IT | Power, cooling, support, staff share |
| Tokens per hour, per model | Platform team | Measure on ROIC's own GPUs and models. Don't use vendor benchmarks |
| Planned utilization | Finance and platform, together | A lower plan means a higher rate. This is a policy choice |

Output tokens cost more compute than input tokens. The lab prices output at 4× input to show that. Measure the real ratio on ROIC's hardware.

**Tools.** Setting a per-call tool price is a business choice, not a compute cost. It can recover the cost of the system behind the tool, or steer behavior: an expensive call gets used deliberately. In this lab, ops spend is mostly ticket calls.

## 3. Two uses of the same numbers

| Use | Question it answers | How to use the rate card |
|---|---|---|
| Chargeback or showback | Which team consumed how much of the shared platform? | Internal rate × usage, by team, monthly |
| Avoided cost (ROI) | What would the same work have cost elsewhere? | Same tokens × a public API list price. Label the source and date |

Keep the two apart in reports. Chargeback recovers cost. Avoided cost argues value. Mixing them inflates both.

## 4. Budgets and limits are policy, not plumbing

| Control | Lab setting | What it says to a team |
|---|---|---|
| Team budget, 30 days | $1 to $5 | "This is your allocation; ask before you exceed it" |
| Requests per minute | 3 to 60 | "Fair share of a shared platform" |
| Allowed models | per team | "Use the model that fits the job" |
| Allowed tools | per team | "Agents touch only the systems you own" |

Two behaviors to know:
- **Budget enforcement can lag.** In the recorded runs, one extra call got through, with calls in sequence. Spend is written a few seconds after each call. Under parallel calls the overshoot is larger: a budget for about 5 calls let 14 of 50 parallel calls through: about 9 more than the budget covers. The overshoot is consistent with calls in flight, not a share of the budget (measured; see [limits.md](limits.md)). Treat a budget as a soft cap.
- **Budgets reset on the stated duration** (`budget_duration: 30d`). Align the reset with Finance's month.

## 5. The 90-day review: what to measure from day one

After the first 90 days, the platform owner reviews these with ROIC's team leads monthly or quarterly. Each comes from a record the platform already keeps.

| KPI | Source | Why it matters |
|---|---|---|
| Active teams and keys per week | LiteLLM spend logs | Adoption beyond the first use case |
| Calls and tokens per team, per model | LiteLLM spend logs | Where demand is growing |
| Tool calls per tool, per team | LiteLLM spend logs | Which internal systems agents rely on |
| Budget used, per team | `/team/list` against budget | Teams near budget are ready to expand |
| Blocked and masked events per 1,000 calls | Guardrail info in spend logs | Compliance posture, and training needs |
| Latency per model | Langfuse | User experience; when to add capacity |
| GPU utilization | The platform's own monitoring, not LiteLLM | The capacity-planning number |
| Cost per completed task (for example, ticket triaged) | Spend logs joined with the team's own outcome data | The value number leadership reads |

The last two connect usage to investment. Rising utilization, plus teams near budget, plus a falling cost per task, is the evidence that justifies the next model, GPU or use case.

## 6. Check the numbers yourself

```bash
python3 scripts/showback.py                      # team x model x tool, team totals vs budget
                                                 # (team totals = all logged spend; counters reset with the budget period)
python3 scripts/showback.py --since <ISO time>   # recompute each row from the rate card; exit 1 on mismatch
python3 scripts/showback.py --json               # for a spreadsheet or BI tool
```

Reconcile recomputes old rows with the current rate card. After a price change, use `--since` from the time of the change.
