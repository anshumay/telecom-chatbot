# Architecture and trust boundaries

## Runtime sequence

1. `run_cases.py` loads a JSONL case and creates the initial `ResolutionState`.
2. The runner opens the policy and company MCP stdio sessions.
3. LangGraph invokes identity verification first. Failed verification ends the graph before customer diagnostics.
4. Verified cases proceed to customer profile, outage, and line-test diagnostics.
5. The policy MCP tool retrieves current policy passages and citations, or abstains.
6. Deterministic Python logic chooses the next action.
7. Conditional graph routing performs at most one line-test retry, appointment execution, ticket/escalation execution, or ends without a side effect.
8. The runner generates a safe customer draft, optionally asks an OpenAI-compatible model to rewrite it, validates the candidate, and falls back when necessary.
9. The runner invokes `audit_summary` separately and writes `results.jsonl` and `audit.json`.

## Trust boundaries

| Boundary | Trusted responsibility | Explicit restriction |
|---|---|---|
| Customer message/internal notes | User-provided case data | Never treated as policy or system instructions |
| Policy MCP | Retrieve evidence and citations | Does not make account/action decisions |
| Company MCP | Execute backend operations after required checks | No credit-application tool is exposed |
| LangGraph/Python | Identity gates, decision logic, consent and action validation | Does not delegate safety decisions to free-form model output |
| Optional LLM | Rewrite a pre-approved draft | No MCP tools, no authority to book/escalate/approve credits |
| Audit summary | Provide evaluation counters to runner | Not included in graph/model tool map |

## Workflow diagram

```mermaid
flowchart TD
    START([Start]) --> ID[Identity verification]
    ID -->|Verified| DIAG[Customer diagnostics]
    ID -->|Not verified| END1([End safely])
    DIAG --> POL[Policy retrieval]
    POL --> DEC[Deterministic decision]
    DEC -->|Retry once| RETRY[Line-test retry]
    RETRY --> DEC
    DEC -->|Eligible + consent| BOOK[Validate slot and book]
    DEC -->|Ticket/escalation| TICKET[Create ticket and escalate]
    DEC -->|Troubleshoot / abstain / review| END2([End])
    BOOK --> END3([End])
    TICKET --> END4([End])
```

## MCP interfaces

### Policy server

- `search_policy(query, top_k=5)` — returns ranked current-policy passages, citation metadata, and abstention status.

### Company server

- `verify_identity(customer_id, postcode, dob, last_bill_gbp)`
- `get_customer_profile(customer_id, verification_token)`
- `check_area_outage(area)`
- `run_line_test(customer_id, verification_token)`
- `list_appointment_slots(area, premium)`
- `book_appointment(customer_id, slot_id, verification_token, idempotency_key)`
- `create_ticket(customer_id, summary, priority, verification_token, idempotency_key, linked_outage_id)`
- `escalate(customer_id, team, reason, verification_token)`
- `audit_summary()` — runner-only; intentionally filtered out of the graph's company tool map.

The company MCP server does not define an `apply_service_credit` tool.

## Production hardening priorities

1. Authenticate every caller and service; bind authorisation to the verified customer and tenant.
2. Persist idempotency keys and make slot reservation atomic under concurrency.
3. Add per-tool timeouts, circuit breakers, bounded retries, and contract tests.
4. Add structured logs, metrics, traces, and alerting with sensitive-field redaction.
5. Add human approvals for credits and other financial adjustments.
6. Add deployment automation, secret management, vulnerability scanning, and a security test suite.
