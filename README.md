# Business Broadband Fault Copilot

A synthetic telecom fault-resolution case study built with **LangGraph** and two **MCP** servers:

- Policy Search MCP: retrieves current policy passages with document/version/section citations and abstention.
- Company Tools MCP: wraps the supplied mock backend for identity, diagnostics, appointments, tickets and escalation.
- Resolution graph: enforces identity, outage, vulnerability, booking-consent and escalation guardrails in code.
- Runner: processes JSONL cases and writes structured results plus a runner-only backend audit.

## Requirements

- Python 3.11 recommended
- A virtual environment
- An OpenAI-compatible endpoint for model-assisted customer-draft wording (optional; safe deterministic drafts are used when unavailable)

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` if you want model-assisted wording. Set all three values for the endpoint:

- `LLM_BASE_URL`: OpenAI-compatible base URL, for example `https://api.openai.com/v1` or a local endpoint.
- `LLM_API_KEY`: provider key (keep this file local; never commit it).
- `MODEL`: model name served by the endpoint.

The model only rewrites a code-generated draft. It cannot choose actions or call tools. If the model is unavailable, times out or produces an unsafe/overlong reply, the deterministic draft is used.

## Run the public cases

From the repository root:

```bash
python run_cases.py --cases data/cases_public.jsonl --out outputs/results.jsonl
```

This starts both stdio MCP servers through the runtime and writes:

- `outputs/results.jsonl`
- `outputs/audit.json`

The runner records tool names. `audit_summary` is invoked only by the runner and is not passed into the resolution graph. `apply_service_credit` is not exposed by the company MCP server. Credits are proposals only.

## Run tests and retrieval evaluation

```bash
pytest -q
python scripts/evaluate_policy_retrieval.py
```

The evaluation set is `data/policy_eval.jsonl`; the existing report is `outputs/policy_retrieval_evaluation.txt`.

## Failure-injection test

To verify safe booking retries:

```bash
BACKEND_FLAKY_BOOKING=1 python scripts/test_end_to_end_p03_booking.py
```

The booking implementation retries a timeout once with the same idempotency key. A repeated call returns the original booking rather than creating a duplicate.

## Design summary

Policy retrieval is a focused MCP tool rather than a separate agent because it has a bounded responsibility and returns evidence, not decisions. The LangGraph workflow uses deterministic code for identity and action guardrails. The model is limited to customer-facing wording, with a validated fallback. See `NOTES.md` for trade-offs, written answers and production follow-ups.
