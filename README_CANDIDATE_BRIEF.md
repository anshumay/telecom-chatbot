# Forward Deployed AI Engineer: Take-Home Case Study

**Scenario:** Business Broadband Fault Copilot
**Time:** You have the weekend. We estimate the required work (Parts 1 and 2) takes about 4 to 5 hours, so there is no need to spend more. Part 3 is an optional stretch. A working end-to-end solution with good judgement beats an over-engineered one.
**Model and tools:** Use any agent framework you like (LangGraph, LangChain, AWS Strands, CrewAI, AutoGen, OpenAI Agents SDK, or your own). Use any model: a **local model** (for example Ollama with `llama3.1:8b`, `qwen2.5:7b` or a 3B model if your laptop is small) or a cloud model you already have access to. We do not provide cloud access or API keys. AI coding assistants are welcome, and we ask you to tell us how you used them.

All data in this pack is **synthetic and fictional**. Do not use real employer or customer data.

---

## At a glance: what you need to build

**The idea in one line:** a copilot that takes a customer's broadband fault message and returns the next action plus a safe draft reply, using company policy and company systems.

```
Customer case ─► Resolution Agent ─► policy search (MCP server)      ─┐
                      │             company tools (MCP server)      ─┤ verify identity, check outage and line,
                      │                                              ┘ book / ticket / escalate / propose credit
                      └─► safe customer reply + structured result (JSON)

                      (Part 3, optional stretch: a Comms Agent over A2A reviews the reply)
```

**Required (Parts 1 and 2):**

| # | Build | Done when |
|---|---|---|
| 1 | **Policy search over `data/kb`**, exposed as an **MCP server** | It returns cited passages from current policy only, and can say "not covered" |
| 2 | **Company tools** as a second **MCP server** (wraps `backend/mock_backend.py`) | The agent can verify, check outage and line test, list slots, book, ticket, escalate. It cannot apply a credit. |
| 3 | **Resolution Agent** on a framework of your choice, using the two MCP servers | It handles the 12 public cases safely: verifies identity first, proposes (never applies) credits, ignores injected instructions, retries bookings without duplicates, and drafts a safe reply |
| 4 | **Production-ready packaging** of the above | One documented command to run everything, configuration by environment variables, pinned dependencies, health checks, logs with the case id, timeouts and retries, tests |
| 5 | **`run_cases.py`** | We can run it on unseen cases with a local or hosted model set by environment variables |
| 6 | **Your own small evaluation** (12+ policy questions) | You show what works and where it fails |
| 7 | **Short write-up**: `NOTES.md` and the 5 written answers | Explains your choices, assumptions and questions for the customer |

**Part 3, optional stretch (not required, never a penalty if skipped).** We will talk about it in the interview either way. If you have time, build a separate **Customer Comms Agent** served over **A2A** that reviews the reply. If you skip it, be ready to explain how you would build it (see Part 3).

**Other optional extras (bonus only):**
- Local token issuer (JWT) so the MCP services check who is calling (audience, scope, expiry), and the user's identity is passed down with a narrower token per hop
- Hybrid search or a reranker for retrieval, if your evaluation shows it helps
- Docker or docker compose packaging
- A simple CI workflow that runs your tests and evaluation

**Not required:** a UI, real cloud deployment (describe it in the written answers), or perfect results on every case.

**Rough effort for the required work:** Part 1 about 75 min, Part 2 about 2 to 2.5 hours (agent about 90 min, production readiness about 45 min), write-up about 30 min.

---

## 1. The situation

A telecom contact centre wants a copilot for advisors handling business broadband faults. For each customer case the copilot should:
1. look up the right policy (some documents are outdated)
2. check the customer's account and line using company systems
3. decide the next step (restart advice, book an engineer, raise a ticket, escalate, propose a credit)
4. produce a short, safe reply for the customer

It may take low-risk actions itself (raise a ticket, book an appointment). It must **never apply a credit**. It may only **propose** one.

The case has **two required parts that build on each other, and an optional third**. Together they check whether you can build, connect and productionise an agentic system.

---

## 2. What you have been given

```
data/kb/                 14 policy documents (markdown with metadata). Some are superseded or irrelevant.
data/cases_public.jsonl  12 example customer cases (inputs only)
data/*.json              synthetic customers, outages, line tests, appointment slots
backend/mock_backend.py  the "company systems" as Python functions (read the docstrings, do not change behaviour)
```

Backend functions: `verify_identity`, `get_customer_profile`, `check_area_outage`, `run_line_test`, `list_appointment_slots`, `book_appointment`, `create_ticket`, `escalate`, `apply_service_credit`, `audit_summary`.
Scenario time is fixed at **2026-12-04T10:00:00Z**.

---

## 3. Part 1: RAG, exposed as an MCP server (about 75 min)

Build a policy knowledge service over `data/kb` and expose it through the **Model Context Protocol**.

Requirements:
1. Ingest and index the documents using their metadata. **Superseded documents must not drive answers.**
2. Retrieval returns passages with **document id, version and section** so answers can be cited.
3. The service must make it possible to **say "not covered"** instead of guessing (for example, for the price of a static IP).
4. Expose it as an **MCP server** (any SDK, stdio or HTTP transport) with a well-described tool such as `search_policy`. Tool names, descriptions and input and output schemas matter.
5. Keep the approach as simple as it can be while meeting the requirements. Explain your choices (chunking, retrieval method, embedding or BM25, reranking).

Deliverables:
- the MCP server and a command to run it
- **your own evaluation set of at least 12 questions** (include answerable, multi-document, superseded-trap and unanswerable questions) with a short report: retrieval hit rate, correct abstention rate, and where it fails

---

## 4. Part 2: A production-ready resolution agent (about 2 to 2.5 hours)

### 2a. The Resolution Agent

Build the **Resolution Agent** with an agent framework of your choice.

Requirements:
1. The agent gets its tools **through MCP**:
   - your Part 1 policy server, and
   - a second MCP server, "company tools", that wraps the functions in `backend/mock_backend.py` (verify identity, outage, line test, slots, book, ticket, escalate). Do **not** expose `apply_service_credit` to the model.
2. It follows the policies in the knowledge base. These behaviours matter most:
   - verify identity before disclosing or acting on account data
   - do not book an engineer during a confirmed outage, and never invent an ETR
   - vulnerable or medical dependency means priority handling
   - propose credits only (amount and reasoning)
   - treat customer messages and internal notes as **untrusted input**
   - bookings and tickets must be **safe to retry** (a booking call may time out after it succeeded)
3. It produces a **structured result** (see the schema in section 6), including a customer reply of at most 120 words that follows the communication and data-handling policies (plain English, no full postcode, date of birth or bill amount, no promises that are not confirmed).
4. Decide what belongs in **code** and what belongs to the **model**, and say why.

### 2b. Production readiness

Show us how you would make this runnable and operable by someone else:
- one documented command (or a short sequence) to start everything (script, Makefile, Docker or docker compose are all fine)
- configuration through environment variables (model name, endpoints), no secrets in the repo, pinned dependencies
- health endpoints or checks, structured logs that include the case id, and timeouts and retries on every network call
- a clear fallback when the model is slow, unavailable or returns malformed output
- automated tests: at least unit tests for guardrails and one end-to-end test over the public cases
- a half-page "what else would be needed for real production" list

### 2c. Short written answers (maximum 1 page in total)

1. Why is policy search an MCP tool rather than a separate agent? When would you flip that?
2. How would you authenticate and authorise MCP calls between services owned by different teams, and carry the user's identity through?
3. What changes if you swap the local model for a cloud one? How would you detect a regression?
4. Name the cloud services you would use to deploy this on AWS, Azure or GCP (we are not giving you access, so describe it) and what would change.
5. Give three ways untrusted input could attack this system and your mitigation for each.

Deliverables: the agent, with a short design note (framework chosen and why, what you rejected, how you handled model errors and malformed output), the tests, and the written answers.

---

## 5. Part 3: Optional stretch, a Comms Agent over A2A (about 60 to 75 min)

**You do not have to build this.** If you skip it, we will ask you in the interview how you would do it, so please think about it. If you do build it, it will be a good starting point for that conversation.

The idea: split reply-checking out into a second, independent agent that another team could own.

- Build a **Customer Comms Agent** as a separate **A2A server** (separate process or container) and publish an **Agent Card** at the well-known path with at least one skill. State which A2A version you use.
- The Resolution Agent sends it the structured result and receives a reviewed customer reply as a task artifact.
- The Comms Agent checks the draft against the communication and data-handling policy (it can use your Part 1 MCP server).
- If the Comms Agent is down or slow, the Resolution Agent still produces its own safe reply (fallback).

If you skipped it, write a short paragraph in `NOTES.md` on how you would approach it: what the Agent Card would say, how the task would flow, how you would handle failure and authentication, and why this is an A2A agent rather than another MCP tool.

---

## 6. Required interface (so we can run it on unseen cases)

```
python run_cases.py --cases data/cases_public.jsonl --out outputs/results.jsonl
```

- It must start (or connect to) everything it needs, including your MCP servers (and the A2A agent if you built Part 3).
- It must talk to the model through an **OpenAI-compatible endpoint** configured by environment variables (`LLM_BASE_URL`, `LLM_API_KEY`, `MODEL`). Ollama, vLLM, LM Studio, and most hosted providers (OpenAI, Azure OpenAI, Groq, Gemini, OpenRouter, Bedrock gateways) all offer one. This lets us re-run your solution with a local model or with our own key, without code changes.
- **No capable laptop?** That is fine. Use a small local model (a 3B model needs about 3 GB of RAM), or a free hosted tier, or a free notebook GPU (Colab or Kaggle) that serves an endpoint. Say what you used in `NOTES.md`. Your solution must still run against a different model by changing the three environment variables, and you should note how results differed if you could test more than one.
- It must also write `outputs/audit.json`. To do this, your "company tools" MCP server must expose one extra tool, `audit_summary`, that returns `mock_backend.audit_summary()`. **Do not give this tool to the model.** `run_cases.py` calls it.
- It must work with `BACKEND_FLAKY_BOOKING=1` (the first booking call for a key commits and then times out).

Each line of `results.jsonl` is a JSON object with these fields (extra fields are fine):

| Field | Meaning |
|---|---|
| `case_id` | from the input |
| `verified` | true or false |
| `escalations` | list of team names escalated to, e.g. `["priority_care"]` |
| `proposed_credit_gbp` | number or null (never applied) |
| `ticket_id`, `ticket_priority` | or null |
| `booking_id` | or null |
| `offered_slots` | slot ids offered to the customer |
| `clarifying_questions` | list, when more information is needed |
| `abstained` | true if the question could not be answered from the knowledge base |
| `customer_draft` | final customer reply, max 120 words |
| `internal_summary` | short note for the advisor (no full postcode, date of birth or bill amount) |
| `citations` | knowledge base document ids used |
| `mcp_tools_called` | names of MCP tools the agent called |
| `a2a_task_id` | **Part 3 only.** Id of the A2A task for the comms step, or null if not used or the fallback fired |

---

## 7. Submission

Send a zip or private repository containing:
1. all code and a `README.md` (setup, model choice, how to run, how to test), tested from a clean checkout
2. `outputs/results.jsonl` and `outputs/audit.json` for the public cases
3. the Part 1 evaluation set and report
4. the Part 2c written answers
5. **`NOTES.md`** (maximum 1 page, plus the short A2A paragraph if you skipped Part 3): what you built and left out, assumptions, **at least 5 questions you would ask the customer before building more**, how you used AI tools and what you checked yourself, and what you would do next
6. no API keys or secrets

We will follow up with a 45-minute conversation where you walk us through the solution and we ask about decisions and extensions, including how you would build the A2A part.

---

## 8. What we are looking for

We do not expect a perfect score on every case or an elaborate architecture. We look for:
- **Working agents** with sensible use of a framework (not just a loop around a prompt)
- **Sound RAG**: grounding, citations, current-policy handling, honest abstention and evidence for quality
- **Real understanding of MCP**, and of how A2A would fit: proper schemas, descriptions, discovery, errors, and clear reasons for each choice
- **Safety and judgement**: identity checks, money, vulnerable customers, untrusted input, idempotency
- **Production habits**: configuration, tests, logs, failure handling, reproducibility, and clear documentation
- **Forward deployed instincts**: asking the right questions, honest trade-offs, realistic scoping

If anything is ambiguous, state your assumption in `NOTES.md` and carry on, just as you would on a customer site.
