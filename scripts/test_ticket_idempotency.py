
import asyncio
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


PROJECT_ROOT = Path(__file__).resolve().parents[1]


async def main():
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp_servers.company_tools_server"],
        cwd=str(PROJECT_ROOT),
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("Company MCP connection established!")

            # Step 1: Verify customer identity.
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

            # Step 2: Prepare a ticket request.
            ticket_args = {
                "customer_id": "C1004",
                "summary": "Customer reports intermittent WiFi connectivity.",
                "priority": "P3",
                "verification_token": token,
                "idempotency_key": "case-P01-ticket-test-001",
                "linked_outage_id": None,
            }

            # Step 3: First ticket creation.
            print("\nFirst ticket request...")

            first_result = await session.call_tool(
                "create_ticket",
                ticket_args,
            )

            if first_result.isError:
                raise RuntimeError(
                    f"First ticket creation failed: {first_result.content}"
                )

            first_ticket = first_result.structuredContent
            print("First ticket:", first_ticket)

            # Step 4: Repeat the exact same request.
            print("\nRepeating the same ticket request...")

            second_result = await session.call_tool(
                "create_ticket",
                ticket_args,
            )

            if second_result.isError:
                raise RuntimeError(
                    f"Ticket retry failed: {second_result.content}"
                )

            second_ticket = second_result.structuredContent
            print("Second ticket:", second_ticket)

            # Step 5: Validate idempotency.
            assert first_ticket["ticket_id"] == second_ticket["ticket_id"]
            assert second_ticket["replayed"] is True

            print("\nTicket idempotency test PASSED!")
            print("Only one logical ticket was created.")


if __name__ == "__main__":
    asyncio.run(main())
