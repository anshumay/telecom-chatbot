# Solution notes

## What I built

I built a LangGraph resolution workflow connected to separate policy-search and company-tools MCP servers. Policy retrieval uses BM25 over current-version documents and returns citations with abstention. The graph verifies identity before account-specific access, checks outages and line tests, offers appointments only for supported fault codes, requires explicit booking consent plus a currently available selected slot, and retries a timed-out booking once with the same idempotency key. It creates idempotent tickets and routes priority, billing, security, pricing and goodwill cases to human teams. The runner writes the required JSONL result and a separate backend audit. The model is used only to rewrite a safe draft; deterministic wording is the fallback.

## Five written answers

**1. Why MCP for policy search rather than a separate agent?** Policy search is a narrow, deterministic capability with a clear input/output contract. MCP makes it discoverable and reusable by multiple agents without adding another planning loop. I would make it a separate agent if the task required multi-step policy interpretation across multiple systems, negotiated clarification, or its own stateful workflow.

**2. How would I secure cross-team MCP calls?** Use OAuth 2.0 client credentials or workload identity for service authentication, short-lived signed tokens with audience and scopes, and mTLS between services. Propagate the authenticated user identity as a signed, immutable claim while issuing narrower service-specific tokens at each hop. Enforce least privilege, tenant/customer binding, expiry, rotation and audit logging at the server boundary.

**3. What changes when swapping local and cloud models?** Endpoint, model name, credentials, latency, rate limits, data residency and provider-specific request/response behaviour change. I would run the same versioned evaluation set against both models, compare action accuracy, abstention, policy citation coverage, safety violations, reply quality, latency and cost, and block rollout on critical safety regressions. Decisions remain in code so model variation cannot authorise sensitive actions.

**4. How would I deploy this?** On AWS: ECS/Fargate for the runner and MCP services, API Gateway or an internal ALB, Secrets Manager, CloudWatch, and S3 for artifacts. On Azure: Container Apps, API Management, Key Vault, Azure Monitor and Blob Storage. On GCP: Cloud Run, API Gateway, Secret Manager, Cloud Logging and Cloud Storage. I would add a managed queue for asynchronous work, private networking, autoscaling, health probes and infrastructure-as-code. The model endpoint would be configurable and governed by the organisation's data-residency controls.

**5. Three untrusted-input attacks and mitigations.** (a) Prompt injection in customer messages or internal notes: treat both as data, detect override attempts, ignore embedded instructions and route suspicious cases to Security. (b) Cross-customer data disclosure: verify identity before profile, line-test, ticket or booking operations; bind every tool call to the verified customer token. (c) Financial/action manipulation such as asking the assistant to apply an unauthorised credit or book an unselected slot: never expose the credit tool, keep booking consent and slot validation in code, and require human approval for credits.

## Assumptions and customer questions

Assumptions: the supplied mock backend is the system of record; scenario time is fixed by the brief; the model may draft wording but cannot decide actions; the public case data is synthetic. No A2A Comms Agent was built because it is optional.

Questions I would ask before production: (1) What are the authoritative identity factors and lockout rules? (2) Who owns policy approval, versioning and effective dates? (3) What exact outage states and ETR confidence levels may be shared? (4) What are the credit calculation, authority and approval workflows for every tier? (5) Which appointment changes/cancellations require customer reconfirmation? (6) What are the retention, residency and redaction requirements for transcripts and audit logs?

## Production work still needed

Add service-to-service OAuth/mTLS and signed user-context propagation; structured JSON logs, metrics, traces and alerting; per-tool deadlines, circuit breakers and bounded retries; persistent idempotency storage; schema validation and contract tests against real MCP servers; concurrency/race tests for slot booking; human approval workflow for credits; secrets management; deployment manifests and CI; red-team tests for prompt injection and data exfiltration; and a monitored, versioned model evaluation/rollback process. The mock backend is synchronous and local, so real production integration would require stronger transactional guarantees and operational SLAs.

## AI assistance

AI coding assistance was used to accelerate scaffolding, code review and documentation. I reviewed the generated changes, kept sensitive actions in deterministic code, and used tests and the supplied mock backend to verify behaviour. The candidate should be prepared to explain and reproduce the key guardrails and idempotency design.
