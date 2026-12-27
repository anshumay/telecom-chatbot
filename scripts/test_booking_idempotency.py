
import asyncio
import os
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


PROJECT_ROOT = Path(__file__).resolve().parents[1]


async def main():
    # Enable the backend's deliberate first-booking timeout.
    server_env = os.environ.copy()
    server_env["BACKEND_FLAKY_BOOKING"] = "1"

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp_servers.company_tools_server"],
        cwd=str(PROJECT_ROOT),
        env=server_env,
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("Company MCP connection established!")

            # Step 1: Verify the synthetic customer.
            verification_result = await session.call_tool(
                "verify_identity",
                {
                    "customer_id": "C1004",
                    "postcode": "CF10 2HQ",
                    "dob": "1968-01-30",
                },
            )

            verification = verification_result.structuredContent

            if not verification or not verification["verified"]:
                raise RuntimeError("Identity verification failed.")

            token = verification["verification_token"]
            print("Identity verified.")

            # Step 2: Prepare one booking request.
            booking_args = {
                "customer_id": "C1004",
                "slot_id": "SLOT-CF10-20261207-AM",
                "verification_token": token,
                "idempotency_key": "case-P01-booking-retry-test-001",
            }

            # Step 3: First attempt should time out after committing.
            print("\nFirst booking attempt...")

            first_result = await session.call_tool(
                "book_appointment",
                booking_args,
            )

            print("First attempt isError:", first_result.isError)

            if not first_result.isError:
                raise AssertionError(
                    "Expected the first attempt to time out. "
                    "Check whether flaky mode is enabled."
                )

            print("First attempt failed as expected.")

            # Step 4: Retry with EXACTLY the same arguments and key.
            print("\nRetrying with the same idempotency key...")

            second_result = await session.call_tool(
                "book_appointment",
                booking_args,
            )

            print("Retry isError:", second_result.isError)

            if second_result.isError:
                print("Retry response:", second_result.content)
                raise RuntimeError("Booking retry failed.")

            print("\nBooking result:")
            print(second_result.structuredContent)

            print("\nIdempotency test completed successfully!")


if __name__ == "__main__":
    asyncio.run(main())
