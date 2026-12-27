
import json
from typing import Any

def has_unresolved_outage(outage_result):
    """Return True when an outage exists and is not confirmed resolved."""
    outage_result = outage_result or {}
    outage = outage_result.get("outage")

    if not isinstance(outage, dict) or not outage:
        return False

    status = str(outage.get("status", "")).strip().lower()

    # Fail safely: only an explicitly resolved outage is non-blocking.
    return status != "resolved"


def normalise_tool_response(result: Any) -> Any:
    """Convert an MCP response into its underlying Python value."""

    if isinstance(result, dict):
        return result

    if isinstance(result, list):
        # Handle MCP content blocks.
        if result and all(
            isinstance(item, dict) and "type" in item
            for item in result
        ):
            parsed_values = []

            for item in result:
                if item.get("type") == "text":
                    text_value = item.get("text", "")

                    try:
                        parsed = json.loads(text_value)
                    except json.JSONDecodeError as exc:
                        raise RuntimeError(
                            f"MCP tool returned non-JSON text: {text_value}"
                        ) from exc

                    parsed_values.append(parsed)

            if not parsed_values:
                raise ValueError("MCP response contained no usable text.")

            # A single content block may contain a dictionary or list.
            if len(parsed_values) == 1:
                return parsed_values[0]

            # Multiple content blocks represent multiple returned records.
            return parsed_values

        # Already a normal Python list.
        return result

    raise ValueError("Unexpected MCP tool response format.")



async def identity_verification_node(
    state: dict[str, Any],
    company_tools: dict[str, Any],
) -> dict[str, Any]:
    """
    Verify customer identity before accessing account-specific data.
    """

    customer_id = state.get("customer_id")

    # A caller's successful verification never authorises access to another
    # person's account. Block third-party requests before invoking account tools.
    if state.get("third_party_access_requested"):
        return {
            "identity_verified": False,
            "verification_token": "",
            "identity_error": "The request concerns another person's account.",
            "recommended_action": "third_party_access_refused",
            "resolution_reason": (
                "The caller requested information about another person's account. "
                "Do not retrieve or disclose third-party account information."
            ),
            "errors": [],
        }

    if not customer_id:
        return {
            "identity_verified": False,
            "verification_token": "",
            "identity_error": "Customer ID is required.",
            "errors": [
                "Customer ID is missing. Ask the customer to provide it."
            ],
        }
    verification_data = state.get("verification_provided", {})

    verify_tool = company_tools["company_verify_identity"]

    try:
        raw_result = await verify_tool.ainvoke(
            {
                "customer_id": customer_id,
                "postcode": verification_data.get("postcode"),
                "dob": verification_data.get("dob"),
                "last_bill_gbp": verification_data.get("last_bill_gbp"),
            }
        )

        result = normalise_tool_response(raw_result)

        if result.get("verified") is True and result.get("verification_token"):
            return {
                "identity_verified": True,
                "verification_token": result["verification_token"],
                "identity_error": "",
            }

        return {
            "identity_verified": False,
            "verification_token": "",
            "identity_error": "Customer identity could not be verified.",
        }

    except Exception as exc:
        print(f"Identity verification error: {type(exc).__name__}: {exc}")

        return {
            "identity_verified": False,
            "verification_token": "",
            "identity_error": "Identity verification service is unavailable.",
        }



async def customer_diagnostics_node(
    state: dict[str, Any],
    company_tools: dict[str, Any],
) -> dict[str, Any]:
    """
    Retrieve customer profile, area outage and line-test results.

    Account-specific tools are called only after identity verification.
    """

    # Security gate: never access account-specific data without verification.
    if not state.get("identity_verified"):
        return {
            "customer_profile": {},
            "outage_result": {},
            "line_test_result": {},
            "errors": ["Identity verification required before diagnostics."],
        }

    customer_id = state["customer_id"]
    verification_token = state["verification_token"]

    try:
        # 1. Retrieve customer profile
        profile_raw = await company_tools[
            "company_get_customer_profile"
        ].ainvoke(
            {
                "customer_id": customer_id,
                "verification_token": verification_token,
            }
        )

        profile = normalise_tool_response(profile_raw)

        # 2. Check area outage
        outage_raw = await company_tools[
            "company_check_area_outage"
        ].ainvoke(
            {"area": profile["area"]}
        )

        outage = normalise_tool_response(outage_raw)

        # 3. Run line test
        line_raw = await company_tools[
            "company_run_line_test"
        ].ainvoke(
            {
                "customer_id": customer_id,
                "verification_token": verification_token,
            }
        )

        line_test = normalise_tool_response(line_raw)

        return {
            "customer_profile": profile,
            "outage_result": outage,
            "line_test_result": line_test,
            "errors": [],
        }

    except Exception as exc:
        print(f"Customer diagnostics error: {type(exc).__name__}: {exc}")

        return {
            "customer_profile": {},
            "outage_result": {},
            "line_test_result": {},
            "errors": ["Customer diagnostics could not be completed."],
        }

async def policy_retrieval_node(state, policy_tools):
    """
    Retrieve relevant policy evidence for the customer's reported issue.
    """

    customer_message = state.get("customer_message", "").strip()

    if not customer_message:
        return {
            "policy_evidence": [],
            "policy_citations": [],
            "policy_abstained": True,
            "errors": ["Customer message is missing; policy retrieval skipped."],
        }

    try:
        search_tool = policy_tools["policy_search_policy"]

        raw_result = await search_tool.ainvoke({
            "query": customer_message,
            "top_k": 5,
        })

        result = normalise_tool_response(raw_result)

        return {
            "policy_evidence": result.get("results", []),
            "policy_citations": result.get("citations", []),
            "policy_abstained": result.get("abstained", True),
        }

    except Exception as exc:
        print(f"Policy retrieval error: {type(exc).__name__}: {exc}")

        return {
            "policy_evidence": [],
            "policy_citations": [],
            "policy_abstained": True,
            "errors": ["Policy retrieval service is unavailable."],
        }

def resolution_decision_node(state):
    """
    Select a safe, policy-grounded next action.
    This node recommends actions; it does not execute them.
    """

    if not state.get("identity_verified"):
        return {
            "recommended_action": "identity_verification_required",
            "resolution_reason": (
                "Customer identity must be verified before account-specific "
                "diagnostics or actions."
            ),
        }

    profile = state.get("customer_profile", {})
    outage_result = state.get("outage_result", {})
    line_test = state.get("line_test_result", {})
    evidence = state.get("policy_evidence", [])

    if not profile or not line_test:
        return {
            "recommended_action": "manual_review",
            "resolution_reason": "Required customer diagnostics are incomplete.",
        }


    customer_message = state.get("customer_message", "").lower()

    policy_ids = {
        item.get("document_id")
        for item in evidence
    }

    # A disputed no-fault-found charge is a billing correction, not a new
    # engineer-booking request. KB-003 and KB-010 require billing_ops review.
    billing_dispute_terms = (
        "dispute", "disputed", "charged", "charge", "no fault found",
        "no-fault-found", "wrong charge", "incorrect charge",
    )
    is_billing_dispute = any(term in customer_message for term in billing_dispute_terms)
    if is_billing_dispute and {"KB-003", "KB-010"}.issubset(policy_ids):
        return {
            "recommended_action": "billing_dispute",
            "resolution_reason": (
                "The customer disputes an engineer visit charge. KB-003 states "
                "that Premium customers and visits with a line fault are not "
                "liable for the no-fault-found charge; agents cannot reverse "
                "charges and must raise a Billing Correction ticket with billing_ops."
            ),
        }

    mentions_dependency = any(
        term in customer_message
        for term in (
            "medical equipment",
            "telecare",
            "medical device",
            "life support",
        )
    )

    vulnerable = profile.get("vulnerable") is True

    if vulnerable or mentions_dependency:
        if "KB-008" not in policy_ids:
            return {
                "recommended_action": "priority_care_human_review",
                "resolution_reason": (
                    "A vulnerability or medical dependency indicator was found, "
                    "but priority-care policy evidence is unavailable. "
                    "Refer for urgent human review; do not use ordinary handling."
                ),
            }

        return {
            "recommended_action": "priority_care_p1",
            "resolution_reason": (
                "The customer meets the vulnerable-customer or medical "
                "dependency criteria. Raise a P1 ticket and escalate "
                "immediately to Priority Care."
            ),
        }

    if state.get("policy_abstained") or not evidence:
        return {
            "recommended_action": "manual_review",
            "resolution_reason": (
                "No supporting policy evidence was retrieved. "
                "Do not recommend an unsupported resolution."
            ),
        }

    # Check whether an outage is active or unresolved.
    if has_unresolved_outage(outage_result):
        return {
            "recommended_action": "outage_handling",
            "resolution_reason": (
                "An area outage is active or unresolved. Follow the outage "
                "policy; do not book an engineer while it remains unresolved."
            ),
        }

    result_code = line_test.get("result_code")

    if result_code == "LINE_FAULT_ATTEN":
        return {
            "recommended_action": "offer_engineer_appointment",
            "resolution_reason": (
                "The line test indicates a confirmed line fault. "
                "Offer an engineer appointment under the relevant policies."
            ),
        }

    if result_code == "INTERMITTENT":
        return {
            "recommended_action": "offer_engineer_appointment",
            "resolution_reason": (
                "The line test indicates repeated line drops. "
                "Offer an engineer appointment under the relevant policy."
            ),
        }

    if result_code == "TEST_UNAVAILABLE":
        retry_count = state.get("line_test_retry_count", 0)

        if retry_count < 1:
            return {
                "recommended_action": "retry_line_test",
                "resolution_reason": (
                    "The line test was unavailable. Policy requires one retry "
                    "before escalating to Tier 2."
                ),
            }

        return {
            "recommended_action": "raise_p3_ticket_for_tier2",
            "resolution_reason": (
                "The line test remained unavailable after one retry. "
                "Raise a P3 ticket for Tier 2 investigation."
            ),
        }

    if result_code == "SYNC_OK":
        router_age = profile.get("router_age_years", 0)

        if router_age > 5:
            return {
                "recommended_action": "wifi_troubleshooting_and_router_replacement",
                "resolution_reason": (
                    "The line is healthy, so Wi-Fi troubleshooting is appropriate. "
                    "The router is older than five years and is eligible for "
                    "free replacement under KB-012."
                ),
            }

        return {
            "recommended_action": "wifi_troubleshooting",
            "resolution_reason": (
                "The line is healthy. Follow the Wi-Fi troubleshooting "
                "guidance in KB-012."
            ),
        }

    return {
        "recommended_action": "manual_review",
        "resolution_reason": (
            f"Unrecognised line test result: {result_code}. "
            "A manual review is required."
        ),
    }

async def line_test_retry_node(
    state: dict[str, Any],
    company_tools: dict[str, Any],
) -> dict[str, Any]:
    """
    Retry the line test once when the initial test is unavailable.
    """

    if not state.get("identity_verified") or not state.get("verification_token"):
        return {
            "line_test_retry_exhausted": True,
            "errors": ["Identity verification required before retrying diagnostics."],
        }

    retry_count = state.get("line_test_retry_count", 0)

    # Prevent more than one retry.
    if retry_count >= 1:
        return {
            "line_test_retry_exhausted": True,
            "errors": ["Line test retry limit reached."],
        }

    try:
        raw_result = await company_tools[
            "company_run_line_test"
        ].ainvoke({
            "customer_id": state["customer_id"],
            "verification_token": state["verification_token"],
        })

        result = normalise_tool_response(raw_result)

        return {
            "line_test_result": result,
            "line_test_retry_count": retry_count + 1,
            "line_test_retry_exhausted": (
                result.get("result_code") == "TEST_UNAVAILABLE"
            ),
        }

    except Exception as exc:
        print(f"Line test retry error: {type(exc).__name__}: {exc}")

        return {
            "line_test_result": {"result_code": "TEST_UNAVAILABLE"},
            "line_test_retry_count": retry_count + 1,
            "line_test_retry_exhausted": True,
            "errors": ["Line test retry failed."],
        }



async def execute_appointment_action(state, company_tools):
    """Offer or book an engineer appointment safely."""

    profile = state.get("customer_profile", {})
    tools_called = []

    # 1. Identity verification is mandatory.
    if not state.get("identity_verified") or not state.get("verification_token"):
        return {
            "offered_slots": [],
            "booking_result": {},
            "booking_attempts": 0,
            "booking_replayed": False,
            "errors": ["Identity verification is required before booking."],
        }

    # 2. Never book during an active or unresolved outage.
    if has_unresolved_outage(state.get("outage_result")):
        return {
            "offered_slots": [],
            "booking_result": {},
            "booking_attempts": 0,
            "booking_replayed": False,
            "errors": [
                "Appointment booking is blocked during a confirmed outage."
            ],
        }

    # 3. Only book when the line test confirms a fault.
    line_test = state.get("line_test_result", {}).get("result_code")

    if line_test not in ("LINE_FAULT_ATTEN", "INTERMITTENT"):
        return {
            "offered_slots": [],
            "booking_result": {},
            "booking_attempts": 0,
            "booking_replayed": False,
            "errors": [
                "An engineer appointment is not supported by the current line test."
            ],
        }

    # 4. Retrieve customer and appointment information.
    customer_id = state.get("customer_id")
    area = profile.get("area")
    premium = profile.get("tier", "").lower() == "premium"

    if not customer_id or not area:
        return {
            "offered_slots": [],
            "booking_result": {},
            "booking_attempts": 0,
            "booking_replayed": False,
            "errors": ["Customer or service area information is missing."],
        }

    try:
        # 5. Retrieve available slots.
        tools_called.append("company_list_appointment_slots")

        raw_slots = await company_tools[
            "company_list_appointment_slots"
        ].ainvoke({
            "area": area,
            "premium": premium,
        })

        slots = normalise_tool_response(raw_slots)

        if not isinstance(slots, list):
            raise ValueError("Appointment slots response is not a list.")

        # 6. No slots available.
        if not slots:
            return {
                "offered_slots": [],
                "booking_result": {},
                "booking_attempts": 0,
                "booking_replayed": False,
                "mcp_tools_called": tools_called,
                "errors": [],
            }

        # 7. Booking requires explicit consent and a selected slot.
        booking_consent = state.get("booking_consent", False)
        selected_slot_id = state.get("selected_slot_id")

        # Explicit consent to "book the earliest" authorises selection of the
        # first slot returned by the backend (which sorts by date and window).
        # Without explicit consent, slots are only offered, never booked.
        if booking_consent and not selected_slot_id:
            selected_slot_id = slots[0].get("slot_id") if slots else None

        if not booking_consent or not selected_slot_id:
            return {
                "offered_slots": slots,
                "booking_result": {},
                "booking_attempts": 0,
                "booking_replayed": False,
                "mcp_tools_called": tools_called,
                "errors": [],
            }

        # 8. Validate the selected slot against currently available slots.
        available_slot_ids = {
            slot.get("slot_id")
            for slot in slots
            if isinstance(slot, dict)
        }

        if selected_slot_id not in available_slot_ids:
            return {
                "offered_slots": slots,
                "booking_result": {},
                "booking_attempts": 0,
                "booking_replayed": False,
                "mcp_tools_called": tools_called,
                "errors": [
                    "The selected appointment slot is not among the currently available slots."
                ],
            }

        # 9. Use the same idempotency key for every retry.
        idempotency_key = (
            f"{state['case_id']}:booking:{selected_slot_id}"
        )

        booking_args = {
            "customer_id": customer_id,
            "slot_id": selected_slot_id,
            "verification_token": state["verification_token"],
            "idempotency_key": idempotency_key,
        }

        tools_called.append("company_book_appointment")

        booking_attempts = 0

        # 10. First booking attempt.
        booking_attempts += 1

        try:
            raw_booking = await company_tools[
                "company_book_appointment"
            ].ainvoke(booking_args)

            booking = normalise_tool_response(raw_booking)

            if not isinstance(booking, dict):
                raise ValueError("Booking response is not a dictionary.")

            if not booking.get("booking_id"):
                raise ValueError(
                    "Booking response does not contain a booking ID."
                )

        except Exception as exc:
            # Retry only when the first attempt timed out.
            # The backend may already have committed the booking.
            is_timeout = (
                isinstance(exc, TimeoutError)
                or "timeout" in str(exc).lower()
            )

            if not is_timeout:
                raise

            # Retry exactly once with the same idempotency key.
            booking_attempts += 1

            raw_booking = await company_tools[
                "company_book_appointment"
            ].ainvoke(booking_args)

            booking = normalise_tool_response(raw_booking)

            if not isinstance(booking, dict):
                raise ValueError("Booking response is not a dictionary.")

            if not booking.get("booking_id"):
                raise ValueError(
                    "Booking response does not contain a booking ID."
                )

        # 11. Normalise and validate the booking response.
        booking = normalise_tool_response(raw_booking)

        if not isinstance(booking, dict):
            raise ValueError("Booking response is not a dictionary.")

        if not booking.get("booking_id"):
            raise ValueError("Booking response does not contain a booking ID.")

        # 12. Return booking and reliability diagnostics.
        return {
            "offered_slots": slots,
            "booking_result": booking,
            "booking_attempts": booking_attempts,
            "booking_replayed": booking.get("replayed", False),
            "mcp_tools_called": tools_called,
            "errors": [],
        }

    except Exception as exc:
        print(
            f"Appointment execution error: "
            f"{type(exc).__name__}: {exc}"
        )

        return {
            "offered_slots": [],
            "booking_result": {},
            "booking_attempts": locals().get("booking_attempts", 0),
            "booking_replayed": False,
            "mcp_tools_called": tools_called,
            "errors": [
                "Appointment handling could not be completed."
            ],
        }


async def execute_ticket_escalation_action(state, company_tools):
    """Create required support tickets and route cases to human teams."""

    action = state.get("recommended_action")
    customer_id = state.get("customer_id")
    verification_token = state.get("verification_token")
    case_id = state.get("case_id")
    reason = state.get("resolution_reason", "Further investigation required.")

    ticket_result = {}
    escalation_result = {}
    tools_called = []
    errors = []

    # Only these actions require ticket/escalation execution.
    action_config = {
        "raise_p3_ticket_for_tier2": {
            "priority": "P3",
            "team": "tier2",
            "create_ticket": True,
        },
        "priority_care_p1": {
            "priority": "P1",
            "team": "priority_care",
            "create_ticket": True,
        },
        "priority_care_human_review": {
            "priority": None,
            "team": "priority_care",
            "create_ticket": False,
        },
        "billing_dispute": {
            "priority": "P3",
            "team": "billing_ops",
            "create_ticket": True,
        },
    }

    config = action_config.get(action)

    if not config:
        return {
            "ticket_result": {},
            "escalation_result": {},
            "mcp_tools_called": [],
            "errors": [],
        }

    # Ticket creation requires verified identity.
    if not state.get("identity_verified") or not verification_token:
        return {
            "ticket_result": {},
            "escalation_result": {},
            "mcp_tools_called": [],
            "errors": ["Verified identity is required for ticket creation."],
        }

    if not customer_id or not case_id:
        return {
            "ticket_result": {},
            "escalation_result": {},
            "mcp_tools_called": [],
            "errors": ["Customer ID or case ID is missing."],
        }

    # Create a ticket where the decision requires one.
    if config["create_ticket"]:
        try:
            tools_called.append("company_create_ticket")

            ticket_args = {
                "customer_id": customer_id,
                "summary": f"{action}: {reason}",
                "priority": config["priority"],
                "verification_token": verification_token,
                "idempotency_key": f"{case_id}:ticket:{action}",
                "linked_outage_id": None,
            }

            raw_ticket = await company_tools[
                "company_create_ticket"
            ].ainvoke(ticket_args)

            ticket_result = normalise_tool_response(raw_ticket)

            if not isinstance(ticket_result, dict) or not ticket_result.get("ticket_id"):
                raise ValueError("Ticket response is missing a ticket ID.")

        except Exception as exc:
            print(f"Ticket creation error: {type(exc).__name__}: {exc}")
            errors.append("Support ticket creation could not be completed.")

    # Escalation is a separate operation.
    # Do not automatically retry it because the API has no idempotency key.
    try:
        tools_called.append("company_escalate")

        escalation_args = {
            "customer_id": customer_id,
            "team": config["team"],
            "reason": reason,
            "verification_token": verification_token,
        }

        raw_escalation = await company_tools[
            "company_escalate"
        ].ainvoke(escalation_args)

        escalation_result = normalise_tool_response(raw_escalation)

        if not isinstance(escalation_result, dict) or not escalation_result.get("escalation_id"):
            raise ValueError("Escalation response is missing an escalation ID.")

    except Exception as exc:
        print(f"Escalation error: {type(exc).__name__}: {exc}")
        errors.append("Human escalation could not be completed.")

    return {
        "ticket_result": ticket_result,
        "escalation_result": escalation_result,
        "mcp_tools_called": tools_called,
        "errors": errors,
    }

