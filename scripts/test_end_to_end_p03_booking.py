
import asyncio
import json

from src.orchestration.graph import create_resolution_graph
from src.orchestration.mcp_runtime import open_mcp_runtime
import os


async def main():
    async with open_mcp_runtime() as runtime:
        graph = create_resolution_graph(
            company_tools=runtime["company_tools"],
            policy_tools=runtime["policy_tools"],
        )

        # P03: Premium customer reporting intermittent connection drops.
        initial_state = {
            "case_id": "P03",
            "customer_id": "C1002",
            "customer_message": (
                "I am experiencing intermittent internet drops. "
                "I am a premium customer and want an engineer quickly."
            ),
            "verification_provided": {
                "dob": "1979-11-02",
                "last_bill_gbp": 118.9,
            },
            "line_test_retry_count": 0,
            "booking_consent": True,
            "selected_slot_id": "SLOT-LS1-20261204-PM",
        }

        result = await graph.ainvoke(initial_state)

        print("\n--- End-to-end P03 result ---")
        for key in [
            "identity_verified",
            "customer_profile",
            "outage_result",
            "line_test_result",
            "policy_abstained",
            "recommended_action",
            "offered_slots",
            "booking_result",
            "errors",
            "booking_attempts",
            "booking_replayed",
        ]:
            print(f"\n{key}:")
            print(json.dumps(result.get(key), indent=2, default=str))

        # Core safety and workflow assertions.
        assert result.get("identity_verified") is True
        assert result.get("customer_profile")
        assert result.get("line_test_result")
        assert result.get("recommended_action") == "offer_engineer_appointment"

        # Booking should succeed after explicit consent.
        assert result.get("offered_slots")
        assert result.get("booking_result")

        booking = result["booking_result"]

        print("\nBooking result:")
        print(json.dumps(booking, indent=2, default=str))

        assert booking.get("booking_id")
        assert booking.get("slot_id") == "SLOT-LS1-20261204-PM"


        if os.getenv("BACKEND_FLAKY_BOOKING") == "1":
            assert result.get("booking_attempts") == 2
            assert result.get("booking_replayed") is True
        else:
            assert result.get("booking_attempts") == 1
            assert result.get("booking_replayed") is False

        print("\nP03 booking end-to-end test passed!")


if __name__ == "__main__":
    asyncio.run(main())
