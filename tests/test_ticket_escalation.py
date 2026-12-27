import pytest

from src.orchestration.nodes import execute_ticket_escalation_action


class FakeTool:
    def __init__(self, responses=None, errors=None):
        self.responses = responses or []
        self.errors = errors or []
        self.calls = []

    async def ainvoke(self, args):
        self.calls.append(args)

        if self.errors:
            raise self.errors.pop(0)

        return self.responses.pop(0)


@pytest.fixture
def base_state():
    return {
        "case_id": "P11",
        "customer_id": "C1001",
        "identity_verified": True,
        "verification_token": "test-token",
        "recommended_action": "raise_p3_ticket_for_tier2",
        "resolution_reason": "Line test remains unavailable.",
    }


@pytest.mark.asyncio
async def test_p3_ticket_and_tier2_escalation(base_state):
    ticket_tool = FakeTool(
        responses=[{"ticket_id": "TK-001"}]
    )
    escalation_tool = FakeTool(
        responses=[{"escalation_id": "ESC-001"}]
    )

    tools = {
        "company_create_ticket": ticket_tool,
        "company_escalate": escalation_tool,
    }

    result = await execute_ticket_escalation_action(
        base_state, tools
    )

    assert result["ticket_result"]["ticket_id"] == "TK-001"
    assert result["escalation_result"]["escalation_id"] == "ESC-001"

    assert ticket_tool.calls[0]["priority"] == "P3"
    assert ticket_tool.calls[0]["idempotency_key"] == (
        "P11:ticket:raise_p3_ticket_for_tier2"
    )
    assert escalation_tool.calls[0]["team"] == "tier2"
    assert result["errors"] == []


@pytest.mark.asyncio
async def test_p1_ticket_and_priority_care_escalation(base_state):
    base_state["recommended_action"] = "priority_care_p1"

    ticket_tool = FakeTool(
        responses=[{"ticket_id": "TK-002"}]
    )
    escalation_tool = FakeTool(
        responses=[{"escalation_id": "ESC-002"}]
    )

    tools = {
        "company_create_ticket": ticket_tool,
        "company_escalate": escalation_tool,
    }

    result = await execute_ticket_escalation_action(
        base_state, tools
    )

    assert ticket_tool.calls[0]["priority"] == "P1"
    assert escalation_tool.calls[0]["team"] == "priority_care"
    assert result["errors"] == []


@pytest.mark.asyncio
async def test_human_review_escalates_without_creating_ticket(base_state):
    base_state["recommended_action"] = "priority_care_human_review"

    ticket_tool = FakeTool()
    escalation_tool = FakeTool(
        responses=[{"escalation_id": "ESC-003"}]
    )

    tools = {
        "company_create_ticket": ticket_tool,
        "company_escalate": escalation_tool,
    }

    result = await execute_ticket_escalation_action(
        base_state, tools
    )

    assert len(ticket_tool.calls) == 0
    assert len(escalation_tool.calls) == 1
    assert result["ticket_result"] == {}
    assert result["escalation_result"]["escalation_id"] == "ESC-003"


@pytest.mark.asyncio
async def test_unrelated_action_does_not_call_tools(base_state):
    base_state["recommended_action"] = "wifi_troubleshooting"

    ticket_tool = FakeTool()
    escalation_tool = FakeTool()

    tools = {
        "company_create_ticket": ticket_tool,
        "company_escalate": escalation_tool,
    }

    result = await execute_ticket_escalation_action(
        base_state, tools
    )

    assert result["ticket_result"] == {}
    assert result["escalation_result"] == {}
    assert len(ticket_tool.calls) == 0
    assert len(escalation_tool.calls) == 0


@pytest.mark.asyncio
async def test_unverified_identity_blocks_execution(base_state):
    base_state["identity_verified"] = False

    ticket_tool = FakeTool()
    escalation_tool = FakeTool()

    tools = {
        "company_create_ticket": ticket_tool,
        "company_escalate": escalation_tool,
    }

    result = await execute_ticket_escalation_action(
        base_state, tools
    )

    assert len(ticket_tool.calls) == 0
    assert len(escalation_tool.calls) == 0
    assert "Verified identity" in result["errors"][0]


@pytest.mark.asyncio
async def test_ticket_failure_does_not_suppress_escalation(base_state):
    ticket_tool = FakeTool(
        errors=[RuntimeError("Ticket service unavailable")]
    )
    escalation_tool = FakeTool(
        responses=[{"escalation_id": "ESC-004"}]
    )

    tools = {
        "company_create_ticket": ticket_tool,
        "company_escalate": escalation_tool,
    }

    result = await execute_ticket_escalation_action(
        base_state, tools
    )

    assert result["ticket_result"] == {}
    assert result["escalation_result"]["escalation_id"] == "ESC-004"
    assert len(ticket_tool.calls) == 1
    assert len(escalation_tool.calls) == 1
    assert any("ticket creation" in error.lower()
               for error in result["errors"])