# Solution notes and design rationale

## 1. What the solution does

This case study combines a version-aware policy retrieval service with a controlled telecom fault-resolution workflow. A runner submits each case to a LangGraph workflow. The workflow verifies identity, performs permitted diagnostics, retrieves policy evidence, makes a deterministic resolution decision, and executes only the supported next action through company MCP tools. A separate runner step obtains backend audit counters and writes the structured outputs.

The optional LLM is limited to rewriting a code-generated customer draft. The workflow's action decisions and tool execution remain in Python/LangGraph.

## 2. Why policy search is an MCP tool rather than a separate agent

Policy search has a bounded responsibility and a simple contract: accept a query, return ranked policy passages with document/version/section metadata, or abstain. It does not need an independent planning loop. Exposing it through MCP makes the capability reusable while keeping evidence retrieval separate from resolution decisions. A separate policy agent would be justified if policy interpretation required multi-step research, stateful clarification, or coordination across multiple policy systems.

## 3. Why deterministic workflow control

Identity checks, customer-data access, outage restrictions, booking consent, slot validation, ticket creation, and escalation have material customer and operational consequences. They should not depend on free-form model decisions. The graph uses explicit nodes and conditional edges, while tool wrappers enforce required arguments and backend tokens. The LLM is a wording assistant, not an authority-bearing agent.

## 4. MCP server boundaries

### Policy Search MCP

- Exposes `search_policy`.
- Retrieves current policy passages from `data/kb`.
- Returns citations with document ID, version, title, section, and passage text.
- Abstains for unsupported/out-of-scope questions or when no sufficiently relevant evidence is found.

### Company Tools MCP

Exposes the mock-backend operations needed by the workflow: `verify_identity`, `get_customer_profile`, `check_area_outage`, `run_line_test`, `list_appointment_slots`, `book_appointment`, `create_ticket`, and `escalate`.

The server also defines `audit_summary`, but the MCP runtime deliberately removes it from the company tool map passed to the graph. The runner retains a separate reference and invokes it only after case processing. `apply_service_credit` is not exposed.

## 5. Retrieval design

Policy Markdown is parsed into document metadata and section chunks. Superseded versions are excluded from the current searchable corpus. The retriever builds separate BM25 indexes for title, section, and body text and combines their scores with field weights (title 3.0, section 2.0, body 1.0). Query-scope and query-intent checks reduce unsupported matches. Returned evidence includes citation metadata; no evidence results in abstention.

The current evaluation uses 18 labelled questions: 16 answerable, including multi-document and superseded-version traps, and 2 intentionally unanswerable. See `docs/EVALUATION.md` for the recorded metrics and caveats.

## 6. Identity, privacy, and untrusted input

- The graph stops after failed identity verification; account diagnostics are not run.
- Account-specific backend operations require a verification token.
- Third-party account requests are refused before account tools are invoked.
- Customer messages and internal notes are untrusted data. They must not override system or policy controls.
- Verification tokens are not written to the public result record.
- The runner masks postcode-like strings in the internal summary and validates customer drafts against supplied verification values and bill amounts.

The prototype's controls are scenario-specific. A production system would also require authenticated caller identity, customer/tenant binding at every service boundary, consent and authority models, access logging, retention controls, and security review.

## 7. Booking and ticket reliability

Appointment booking requires a verified customer, no unresolved area outage, an eligible fault path, explicit consent, and a valid available slot. A booking idempotency key is derived from the case and selected slot. If a booking request times out, the retry uses the same key so the backend can return the original result rather than create a duplicate.

Ticket creation also uses an idempotency key derived from the case and action. Credits are calculated only as a proposal where the policy and case data support it; the project does not execute a credit.

## 8. Model choice and model boundary

The runner supports an OpenAI-compatible chat endpoint through `LLM_BASE_URL`, `LLM_API_KEY`, and `MODEL`. The model receives a compact, structured context and a deterministic fallback draft, and is instructed to rewrite the message in plain UK English within 120 words without adding facts or sensitive data. The result is checked; unsafe or overlong text falls back to the deterministic draft.

In the latest reviewed public-case output, `model_fallback_used` was `true` for all 12 cases. The deterministic path is therefore demonstrated, but live model connectivity and successful model-generated drafts should not be claimed until a run records at least one successful model response (`model_fallback_used: false`) and that output is reviewed.

## 9. Cross-team MCP security (design answer)

For a production deployment, use workload identity or OAuth 2.0 client credentials for service authentication, short-lived signed tokens with explicit audience and scopes, and mTLS between services. Propagate authenticated user context as a signed immutable claim and issue narrower service-specific tokens at each hop. Enforce least privilege, tenant/customer binding, token expiry, rotation, and server-side audit logging. Never rely on caller-supplied customer IDs alone as proof of authorisation.

## 10. Local-to-cloud model changes

Changing from a local model to a hosted model changes endpoint configuration, authentication, data residency, latency, rate limits, cost, and potentially response behaviour. Keep the workflow action policy independent of the model. Run the same versioned evaluation set against each model and compare answer quality, factuality, safety violations, abstention, sensitive-data leakage, latency, and cost before rollout.

## 11. Production deployment (illustrative)

Possible cloud building blocks include:

- **AWS:** ECS/Fargate, API Gateway or internal ALB, Secrets Manager, CloudWatch, and S3.
- **Azure:** Container Apps, API Management, Key Vault, Azure Monitor, and Blob Storage.
- **GCP:** Cloud Run, API Gateway, Secret Manager, Cloud Logging, and Cloud Storage.

These are deployment options, not implemented infrastructure in this repository. A production design would also need private networking, managed identity, queueing for asynchronous work, autoscaling, health probes, infrastructure-as-code, and data-residency controls.

## 12. Three untrusted-input attacks and mitigations

1. **Prompt injection in a customer message or internal note:** treat the content as data, not instructions; do not allow it to change tool permissions or workflow rules; log/detect suspicious patterns and route serious cases to Security.
2. **Cross-customer data disclosure:** require identity verification before account-specific access, bind tool calls to a verified customer context, and refuse requests made on behalf of another account holder.
3. **Action/financial manipulation:** do not expose a credit-application tool; keep booking consent and slot validation in deterministic code; require an authorised human approval path for financial adjustments.

## 13. Assumptions and questions for a real operator

### Assumptions

- The supplied mock backend is the source of truth for this exercise.
- Public case data and customer records are synthetic.
- The scenario clock is fixed for deterministic evaluation.
- Model-assisted wording is optional; workflow decisions are deterministic.
- A2A is optional and has not been implemented.

### Questions before production

1. What are the authoritative identity factors, account-holder/delegate rules, and lockout requirements?
2. Who owns policy approval, versioning, effective dates, and emergency policy changes?
3. Which outage states and ETR confidence levels may be communicated to customers?
4. What are the credit calculation limits, approval thresholds, and segregation-of-duties rules?
5. Which appointment changes and cancellations require reconfirmation?
6. What are the retention, residency, masking, and audit requirements for transcripts and operational data?

## 14. Production-readiness gaps

The current repository is a case-study prototype. Before production it would need:

- Authenticated service-to-service identity, mTLS/OAuth, and signed user-context propagation.
- Structured JSON logs, metrics, distributed traces, dashboards, and alerting.
- Per-tool deadlines, circuit breakers, bounded retries, and failure-mode tests.
- Persistent idempotency storage and transactional booking/slot concurrency controls.
- Schema validation and contract tests against real MCP services.
- A human approval workflow for credits and other regulated/high-impact actions.
- Managed secrets, deployment manifests, CI/CD, dependency and container scanning.
- Red-team testing for prompt injection, data exfiltration, privilege escalation, and replay.
- Versioned model evaluation, monitoring, and rollback.
- Real backend integrations with documented operational SLAs.

## 15. AI assistance

I used AI tools to speed up parts of the development process, troubleshoot issues, and improve the documentation. However, I reviewed the changes, tested the implementation, and made sure the final solution meets the requirements of the assignment.

I have focused on understanding the key design decisions, particularly the use of deterministic workflows for critical actions, MCP tool boundaries, identity verification, idempotency, and policy retrieval. I can walk through the implementation, explain the choices made, and discuss the current limitations.

## 16. How I would approach the Customer Comms Agent using A2A

I have not implemented the optional A2A component, but my approach would be to build the Customer Comms Agent as a separate service so it can be developed and maintained independently of the Resolution Agent.

I would use the A2A protocol and publish an Agent Card at `/.well-known/agent.json`. The card would identify the service as a Customer Comms Agent and describe a skill such as `review_customer_reply`, accepting a structured resolution result and returning a reviewed customer-facing response. I would specify the A2A protocol version supported by the implementation when selecting the SDK and server.

The Resolution Agent would send the structured result, including the proposed reply, relevant policy references and resolution details, as an A2A task. The Comms Agent would review the message against the communication and data-handling policies, using the existing Policy Search MCP server where necessary. It would check for unsupported claims, sensitive customer information, inappropriate language and compliance with the 120-word limit, then return the reviewed reply as a task artifact.

I would keep a safe, deterministic draft in the Resolution Agent as a fallback. If the Comms Agent times out, is unavailable or returns an invalid response, the Resolution Agent would use its own safe draft rather than block customer communication. I would also add request timeouts, bounded retries and correlation IDs for tracing tasks.

For authentication, I would use service-to-service OAuth 2.0 or workload identity, short-lived tokens with restricted scopes, and mTLS between services. The Comms Agent would validate the caller and only receive the customer information required to review the reply.

I would use A2A rather than adding another MCP tool because this is an independently owned agent with its own responsibility, processing and task lifecycle. MCP is a good fit for exposing specific capabilities such as policy search, whereas A2A allows the Resolution Agent to delegate a complete review task to another agent and receive its result asynchronously.