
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
            print("\nCompany MCP connection established!")

            # 1. Discover available tools
            response = await session.list_tools()

            print("\nAvailable tools:")
            for tool in response.tools:
                print(f"- {tool.name}")

            tool_names = {tool.name for tool in response.tools}

            assert "audit_summary" in tool_names
            assert "apply_service_credit" not in tool_names

            print("\nCompany MCP tool exposure checks passed.")

            # 2. Verify identity using public test case P01
            print("\nTesting identity verification...")

            verification = await session.call_tool(
                "verify_identity",
                {
                    "customer_id": "C1004",
                    "postcode": "CF10 2HQ",
                    "dob": "1968-01-30",
                },
            )

            data = verification.structuredContent
            print("Verification:", {
                "verified": data["verified"]
            })

            if not data["verified"]:
                print("Verification failed. Stopping test.")
                return

            token = data["verification_token"]

            # 3. Retrieve customer profile
            profile_result = await session.call_tool(
                "get_customer_profile",
                {
                    "customer_id": "C1004",
                    "verification_token": token,
                },
            )

            profile = profile_result.structuredContent
            print("\nCustomer profile retrieved.")
            print("Customer area:", profile["area"])

            # 4. Check area outage
            outage_result = await session.call_tool(
                "check_area_outage",
                {
                    "area": profile["area"],
                },
            )

            print("\nOutage result:")
            print(outage_result.structuredContent)

            # 5. Run line test
            line_result = await session.call_tool(
                "run_line_test",
                {
                    "customer_id": "C1004",
                    "verification_token": token,
                },
            )

            print("\nLine test result:")
            print(line_result.structuredContent)

            slots_result = await session.call_tool(
            "list_appointment_slots",
                {
                    "area": profile["area"],
                    "premium": False
                },
             )

            print("\nAvailable appointment slots:")
            print(slots_result.structuredContent)


if __name__ == "__main__":
    asyncio.run(main())
