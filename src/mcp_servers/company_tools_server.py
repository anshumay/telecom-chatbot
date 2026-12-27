
from typing import Any

from mcp.server.fastmcp import FastMCP
from backend import mock_backend

mcp = FastMCP("Company Tools Server")


@mcp.tool()
def verify_identity(
    customer_id: str,
    postcode: str | None = None,
    dob: str | None = None,
    last_bill_gbp: float | None = None,
) -> dict[str, Any]:
    """Verify customer identity using two of three supplied details."""
    return mock_backend.verify_identity(
        customer_id=customer_id,
        postcode=postcode,
        dob=dob,
        last_bill_gbp=last_bill_gbp,
    )


@mcp.tool()
def get_customer_profile(
    customer_id: str,
    verification_token: str,
) -> dict[str, Any]:
    """Retrieve private customer profile after identity verification."""
    return mock_backend.get_customer_profile(
        customer_id, verification_token
    )


@mcp.tool()
def check_area_outage(area: str) -> dict[str, Any]:
    """Check whether a known service outage affects an area."""
    return mock_backend.check_area_outage(area)


@mcp.tool()
def run_line_test(
    customer_id: str,
    verification_token: str,
) -> dict[str, Any]:
    """Run a broadband line test for a verified customer."""
    return mock_backend.run_line_test(
        customer_id, verification_token
    )


@mcp.tool()
def list_appointment_slots(
    area: str,
    premium: bool = False,
) -> list[dict[str, Any]]:
    """List available engineer appointment slots for an area."""
    return mock_backend.list_appointment_slots(area, premium)


@mcp.tool()
def book_appointment(
    customer_id: str,
    slot_id: str,
    verification_token: str,
    idempotency_key: str,
) -> dict[str, Any]:
    """Book an engineer appointment using an idempotency key."""
    return mock_backend.book_appointment(
        customer_id,
        slot_id,
        verification_token,
        idempotency_key,
    )

@mcp.tool()
def create_ticket(
    customer_id: str,
    summary: str,
    priority: str,
    verification_token: str,
    idempotency_key: str,
    linked_outage_id: str | None = None,
) -> dict[str, Any]:
    """Create a support ticket with a safe-to-retry idempotency key."""
    return mock_backend.create_ticket(
        customer_id,
        summary,
        priority,
        verification_token,
        idempotency_key,
        linked_outage_id,
    )


@mcp.tool()
def escalate(
    customer_id: str,
    team: str,
    reason: str,
    verification_token: str | None = None,
) -> dict[str, Any]:
    """Escalate a customer issue to an authorised human support team."""
    return mock_backend.escalate(
        customer_id,
        team,
        reason,
        verification_token,
    )


# Runner-only tool. Do not pass this tool to the LLM.
@mcp.tool()
def audit_summary() -> dict[str, Any]:
    """Return backend audit metrics for the evaluation runner."""
    return mock_backend.audit_summary()


if __name__ == "__main__":
    mcp.run(transport="stdio")
