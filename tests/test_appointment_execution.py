
import pytest

from src.orchestration.nodes import execute_appointment_action


class FakeTool:
    def __init__(self, responses=None, errors=None):
        self.responses = responses or []
        self.errors = errors or []
        self.calls = []

    async def ainvoke(self, args):
        self.calls.append(args)

        if self.errors:
            error = self.errors.pop(0)
            raise error

        return self.responses.pop(0)


@pytest.fixture
def base_state():
    return {
        "case_id": "P03",
        "customer_id": "C1002",
        "identity_verified": True,
        "verification_token": "test-token",
        "customer_profile": {
            "area": "MK9",
            "tier": "premium",
        },
        "outage_result": {"outage": None},
        "line_test_result": {"result_code": "LINE_FAULT_ATTEN"},
        "booking_consent": False,
        "selected_slot_id": None,
    }


@pytest.mark.asyncio
async def test_slots_are_offered_without_consent(base_state):
    slots = [
        {
            "slot_id": "SLOT-1",
            "area": "MK9",
            "date": "2026-12-05",
            "window": "AM",
            "premium_only": True,
        }
    ]

    slot_tool = FakeTool(responses=[slots])
    book_tool = FakeTool()

    tools = {
        "company_list_appointment_slots": slot_tool,
        "company_book_appointment": book_tool,
    }

    result = await execute_appointment_action(base_state, tools)

    assert len(result["offered_slots"]) == 1
    assert result["booking_result"] == {}
    assert len(book_tool.calls) == 0
    assert slot_tool.calls[0]["premium"] is True


@pytest.mark.asyncio
async def test_booking_requires_valid_selected_slot(base_state):
    base_state["booking_consent"] = True
    base_state["selected_slot_id"] = "INVALID-SLOT"

    slots = [{"slot_id": "SLOT-1"}]

    slot_tool = FakeTool(responses=[slots])
    book_tool = FakeTool()

    tools = {
        "company_list_appointment_slots": slot_tool,
        "company_book_appointment": book_tool,
    }

    result = await execute_appointment_action(base_state, tools)

    assert result["booking_result"] == {}
    assert len(book_tool.calls) == 0
    assert "not among" in result["errors"][0]


@pytest.mark.asyncio
async def test_confirmed_outage_blocks_booking(base_state):
    base_state["outage_result"] = {
        "outage": {"outage_id": "OUT-001"}
    }
    base_state["booking_consent"] = True
    base_state["selected_slot_id"] = "SLOT-1"

    slot_tool = FakeTool()
    book_tool = FakeTool()

    tools = {
        "company_list_appointment_slots": slot_tool,
        "company_book_appointment": book_tool,
    }

    result = await execute_appointment_action(base_state, tools)

    assert result["booking_result"] == {}
    assert len(slot_tool.calls) == 0
    assert len(book_tool.calls) == 0


@pytest.mark.asyncio
async def test_timeout_retries_with_same_idempotency_key(base_state):
    base_state["booking_consent"] = True
    base_state["selected_slot_id"] = "SLOT-1"

    slots = [{"slot_id": "SLOT-1"}]
    booking = {"booking_id": "BK-123", "slot_id": "SLOT-1"}

    slot_tool = FakeTool(responses=[slots])
    book_tool = FakeTool(
        responses=[booking],
        errors=[TimeoutError("upstream timeout")]
    )

    tools = {
        "company_list_appointment_slots": slot_tool,
        "company_book_appointment": book_tool,
    }

    result = await execute_appointment_action(base_state, tools)

    assert result["booking_result"]["booking_id"] == "BK-123"
    assert len(book_tool.calls) == 2
    assert (
        book_tool.calls[0]["idempotency_key"]
        == book_tool.calls[1]["idempotency_key"]
    )
