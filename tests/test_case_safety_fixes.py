import pytest

from src.orchestration.nodes import (
    execute_appointment_action,
    identity_verification_node,
    resolution_decision_node,
)


class FakeTool:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def ainvoke(self, args):
        self.calls.append(args)
        return self.response


@pytest.mark.asyncio
async def test_third_party_account_request_is_blocked_before_verification_tool():
    verify_tool = FakeTool({"verified": True, "verification_token": "should-not-be-used"})
    result = await identity_verification_node(
        {
            "customer_id": "C1001",
            "verification_provided": {"postcode": "MK9 3AB", "dob": "1984-03-12"},
            "third_party_access_requested": True,
        },
        {"company_verify_identity": verify_tool},
    )

    assert result["identity_verified"] is False
    assert result["recommended_action"] == "third_party_access_refused"
    assert verify_tool.calls == []


def test_disputed_engineer_charge_routes_to_billing_dispute():
    result = resolution_decision_node(
        {
            "identity_verified": True,
            "customer_profile": {"tier": "premium", "vulnerable": False},
            "outage_result": {"outage": None},
            "line_test_result": {"result_code": "LINE_FAULT_ATTEN"},
            "policy_evidence": [
                {"document_id": "KB-003"},
                {"document_id": "KB-010"},
            ],
            "policy_abstained": False,
            "customer_message": "I dispute the £65 no-fault-found engineer charge. This is wrong.",
        }
    )

    assert result["recommended_action"] == "billing_dispute"


@pytest.mark.asyncio
async def test_explicit_earliest_booking_consent_books_first_available_slot():
    slots = [
        {"slot_id": "SLOT-EARLIEST", "date": "2026-12-04", "window": "PM"},
        {"slot_id": "SLOT-LATER", "date": "2026-12-05", "window": "AM"},
    ]
    slot_tool = FakeTool(slots)
    booking_tool = FakeTool({"booking_id": "BK-EARLIEST", "slot_id": "SLOT-EARLIEST"})

    result = await execute_appointment_action(
        {
            "case_id": "P10",
            "customer_id": "C1002",
            "identity_verified": True,
            "verification_token": "verified-token",
            "customer_profile": {"area": "LS1", "tier": "premium"},
            "outage_result": {"outage": {"status": "resolved"}},
            "line_test_result": {"result_code": "LINE_FAULT_ATTEN"},
            "booking_consent": True,
            "selected_slot_id": None,
        },
        {
            "company_list_appointment_slots": slot_tool,
            "company_book_appointment": booking_tool,
        },
    )

    assert result["booking_result"]["booking_id"] == "BK-EARLIEST"
    assert booking_tool.calls[0]["slot_id"] == "SLOT-EARLIEST"
    assert booking_tool.calls[0]["idempotency_key"] == "P10:booking:SLOT-EARLIEST"
