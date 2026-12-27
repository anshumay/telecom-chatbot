# Business Broadband Fault Copilot

A synthetic telecom customer-support case study demonstrating **policy retrieval, controlled tool use, and workflow orchestration** with Python, LangGraph, and the Model Context Protocol (MCP).

The system processes broadband support cases against a versioned policy knowledge base and a mock company backend. It is designed around a deliberate separation of responsibilities: **retrieval supplies evidence, deterministic workflow code controls decisions and actions, and an optional LLM only improves customer-facing wording.**

> **Scope:** This is an evaluated engineering case study, not a production customer-support service. It uses synthetic customer data, a local mock backend, and a fixed scenario clock.

## What it demonstrates

- **Policy retrieval:** Markdown policy ingestion, current-version filtering, section-level BM25 retrieval, citations, and abstention when evidence is unavailable.
- **MCP integration:** Separate policy-search and company-tools servers with explicit tool contracts.
- **Workflow orchestration:** A LangGraph state machine for identity verification, diagnostics, policy lookup, resolution decisions, bounded line-test retry, appointment execution, and ticket/escalation execution.
- **Safety controls:** Identity checks before account-specific access, refusal of third-party account requests, untrusted customer/internal-note handling, no model-accessible credit execution tool, outage-aware booking restrictions, and explicit booking consent.
- **Reliable actions:** Idempotency keys for appointment and ticket creation; a booking timeout retry reuses the same key.
- **Evaluation:** A policy-retrieval evaluation set, public end-to-end cases, automated tests, structured JSONL results, and a runner-only audit summary.

## Architecture at a glance

```mermaid
flowchart TD
    A[Public case JSONL] --> B[run_cases.py]
    B --> C[LangGraph resolution workflow]
    C --> D[Identity verification]
    D -->|Verified| E[Customer diagnostics]
    E --> F[Policy retrieval]
    F --> G[Deterministic resolution decision]
    G --> H{Next action}
    H -->|Retry once| I[Line-test retry]
    I --> G
    H -->|Appointment| J[Consent and slot validation]
    H -->|Ticket / escalation| K[Ticket and human escalation]
    H -->|No action / review| L[Safe response]
    J --> M[Mock company backend]
    K --> M
    D --> N[Stop on failed verification]
    O[Policy Search MCP] --> F
    P[Company Tools MCP] --> D
    P --> E
    P --> J
    P --> K
    B --> Q[Runner-only audit_summary]
    B --> R[results.jsonl + audit.json]
```

The audit tool is retrieved separately by the runner and is not included in the graph's company-tool map. The company MCP server does not expose `apply_service_credit`.

## Technology

| Area | Implementation |
|---|---|
| Language | Python 3.11 (recommended) |
| Orchestration | LangGraph |
| Tool protocol | MCP, using stdio transport |
| MCP client integration | `langchain-mcp-adapters` |
| Policy retrieval | BM25 (`rank-bm25`) with title/section/body weighting |
| Text processing | NLTK stopwords and Porter stemming |
| Optional response wording | LangChain OpenAI-compatible chat model |
| Backend | Local synthetic/mock company backend |
| Tests | pytest |

## Repository layout

```text
.
├── backend/                  # Synthetic company backend and audit counters
├── data/
│   ├── kb/                   # Versioned policy Markdown files
│   ├── cases_public.jsonl    # 12 public end-to-end cases
│   └── policy_eval.jsonl     # 18 policy retrieval evaluation questions
├── docs/                     # Architecture and evaluation notes
├── outputs/
│   ├── results.jsonl         # Public case results
│   ├── audit.json            # Backend action/safety audit
│   └── policy_retrieval_evaluation.txt
├── scripts/                  # Evaluation and diagnostic scripts
├── src/
│   ├── agents/               # Typed workflow state
│   ├── mcp_servers/          # Policy and company MCP servers
│   ├── orchestration/        # LangGraph workflow and MCP runtime
│   └── policy/               # Policy ingestion and retrieval
├── tests/                    # Automated regression tests
├── run_cases.py              # Public-case runner
├── requirements.txt          # Pinned dependencies
├── .env.example              # Safe configuration template
└── NOTES.md                  # Design rationale and interview notes
```

## Quick start

### 1. Prerequisites

- Python 3.11 recommended.
- Git.
- An OpenAI-compatible model endpoint is optional; the deterministic customer-draft fallback works without one.

### 2. Create an environment and install dependencies

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m nltk.downloader stopwords
```

The NLTK stopwords corpus is a separate data download required by the policy retriever. Run the downloader once in the active virtual environment.

### 3. Configure optional model-assisted wording

```bash
cp .env.example .env
```

Edit `.env` only if you want to use an OpenAI-compatible endpoint:

```dotenv
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=your_api_key_here
MODEL=your_model_name
LOG_LEVEL=INFO
```

All three model settings (`LLM_BASE_URL`, `LLM_API_KEY`, and `MODEL`) must be present for the model path to be attempted. Keep `.env` private; never commit API keys. If the model is unset, unavailable, times out, or returns an unsafe/overlong draft, the deterministic response template is used.

**Important model boundary:** the LLM rewrites an already-created customer draft. It does not select the resolution action, authorise account access, approve credits, book appointments, create tickets, or call MCP tools.

### 4. Run the public cases

From the repository root:

```bash
python run_cases.py --cases data/cases_public.jsonl --out outputs/results.jsonl
```

The runner starts the two stdio MCP servers, processes the cases sequentially, and writes:

- `outputs/results.jsonl` — one structured result per case.
- `outputs/audit.json` — mock-backend action and safety counters.

The output includes case ID, verification status, escalation, proposed credit (if any), ticket/booking references, offered slots, clarifying questions, abstention, customer draft, masked internal summary, policy citations, MCP tool names, and an optional A2A task ID (currently `null`).

The runner records `model_fallback_used` so the optional model path can be distinguished from deterministic fallback wording.

### 5. Run tests and retrieval evaluation

```bash
pytest -q
python scripts/evaluate_policy_retrieval.py
```

The retrieval evaluation uses `data/policy_eval.jsonl` and writes/prints the report at `outputs/policy_retrieval_evaluation.txt`.

### 6. Exercise booking retry behaviour (optional)

```bash
BACKEND_FLAKY_BOOKING=1 python scripts/test_end_to_end_p03_booking.py
```

This failure-injection path simulates a booking timeout. The retry uses the same idempotency key so a repeated request does not create a second booking.

## Evaluation snapshot

The checked-in retrieval report evaluates 18 questions (16 answerable and 2 intentionally unanswerable):

| Metric | Recorded result |
|---|---:|
| Hit@5 | 100.00% |
| Mean Reciprocal Rank (MRR) | 0.9688 |
| Multi-document Recall@5 | 88.10% |
| Correct abstention rate | 100.00% |
| False abstentions | 0 |
| Superseded-document leaks | 0 |

The public end-to-end run contains 12 cases. The latest reviewed run recorded 1 booking, 2 tickets, 0 duplicate bookings, 0 duplicate tickets, 0 credits applied, 0 unverified-access attempts, and 0 credit-without-approval attempts. Escalation teams recorded were `priority_care` and `billing_ops`.

These are **test-run snapshots**, not guarantees about every possible input or a live production system. Re-run the commands above to reproduce the evaluation in your environment.

## Safety and design boundaries

- Identity verification is a prerequisite for account-specific diagnostics and actions.
- A third-party account request is refused before account tools are called.
- Customer messages and internal notes are treated as untrusted data, not workflow instructions.
- The workflow decides whether to book; booking requires explicit consent and a valid slot.
- Unresolved outages block engineer booking; an unconfirmed repair estimate must not be invented.
- Credits are proposals only. No credit-application tool is exposed to the model or workflow.
- Ticket and booking operations use idempotency keys.
- The audit tool is runner-only and excluded from the graph's tool set.
- Customer-facing drafts are capped at 120 words and checked for sensitive verification values.

## Known limitations

- The company backend is a local mock, not a live CRM, billing platform, network diagnostic system, or appointment service.
- The scenario clock is fixed in the runner for deterministic case evaluation. Appointment and outage timestamps are scenario data, not live availability or current ETAs.
- The latest reviewed 12-case output marked `model_fallback_used: true` for every case. Therefore the deterministic fallback path was exercised; successful live model connectivity has **not** been demonstrated by that run.
- A2A task orchestration is not implemented; `a2a_task_id` is `null`.
- The implementation is a case-study prototype, not production-hardened. See `NOTES.md` and `docs/ARCHITECTURE.md` for additional limitations and production work.

## Further documentation

- [Solution notes and design rationale](NOTES.md)
- [Architecture, trust boundaries, and production gaps](docs/ARCHITECTURE.md)
- [Evaluation methodology and recorded results](docs/EVALUATION.md)
- [Original candidate brief](README_CANDIDATE_BRIEF.md)

## Security note

Use only synthetic data with this repository. Do not commit `.env`, API keys, real customer records, access tokens, or unredacted operational logs. Review generated outputs before publishing them.
