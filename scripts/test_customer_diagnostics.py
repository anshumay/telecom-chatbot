
import asyncio
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from src.orchestration.nodes import (
    identity_verification_node,
    customer_diagnostics_node,
)


async def main():
    client = MultiServerMCPClient(
        {
            "company": {
                "command": sys.executable,
                "args": ["-m", "src.mcp_servers.company_tools_server"],
                "transport": "stdio",
            }
        }
    )

    # Keep one MCP session alive for all tool calls.
    async with client.session("company") as session:
        tools = await load_mcp_tools(session)

        company_tools = {
            f"company_{tool.name}": tool
            for tool in tools
        }

        # First verify identity.
        state = {
            "customer_id": "C1004",
            "verification_provided": {
                "postcode": "CF10 2HQ",
                "dob": "1968-01-30",
            },
        }

        identity_result = await identity_verification_node(
            state, company_tools
        )
        state.update(identity_result)

        print("\n--- Identity verification ---")
        print(identity_result)

        assert identity_result["identity_verified"] is True

        # Now retrieve customer diagnostics using the same session.
        diagnostics_result = await customer_diagnostics_node(
            state, company_tools
        )

        print("\n--- Customer diagnostics ---")
        print(diagnostics_result)

        assert diagnostics_result["customer_profile"]["area"] == "CF10"
        assert "outage" in diagnostics_result["outage_result"]
        assert diagnostics_result["line_test_result"]["result_code"] == "SYNC_OK"
        assert diagnostics_result["errors"] == []

        print("\nCustomer diagnostics test passed!")

        # Security test: unverified state must be blocked.
        unverified_state = {
            "customer_id": "C1004",
            "identity_verified": False,
        }

        blocked_result = await customer_diagnostics_node(
            unverified_state, company_tools
        )

        print("\n--- Unverified diagnostics attempt ---")
        print(blocked_result)

        assert blocked_result["customer_profile"] == {}
        assert blocked_result["errors"]

        print("\nIdentity security gate test passed!")


if __name__ == "__main__":
    asyncio.run(main())
