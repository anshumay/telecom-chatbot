
from typing import Any, TypedDict


class ResolutionState(TypedDict, total=False):
    # Input
    case_id: str
    customer_id: str
    customer_message: str
    verification_provided: dict[str, Any]
    line_test_retry_count: int
    line_test_retry_exhausted: bool
    booking_consent: bool
    selected_slot_id: str
    third_party_access_requested: bool

    # Identity verification
    identity_verified: bool
    verification_token: str
    identity_error: str

    # Customer and network information
    customer_profile: dict[str, Any]
    outage_result: dict[str, Any]
    line_test_result: dict[str, Any]

    # Policy retrieval
    policy_evidence: list[dict[str, Any]]
    policy_citations: list[dict[str, Any]]
    policy_abstained: bool

    # Resolution
    recommended_action: str
    resolution_reason: str
    ticket_result: dict[str, Any]
    booking_result: dict[str, Any]
    booking_attempts: int
    booking_replayed: bool
    escalation_result: dict[str, Any]
    offered_slots: list[dict[str, Any]]
    action_execution_result: dict[str, Any]
    proposed_credit_gbp: float
    mcp_tools_called: list[str]

    # Final response
    customer_reply: str
    final_result: dict[str, Any]
    errors: list[str]
