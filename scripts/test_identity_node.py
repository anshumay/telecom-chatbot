
import asyncio
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient
from src.orchestration.nodes import identity_verification_node


async def main():
    client = MultiServerMCPClient(
        {
            "company": {
                "command": sys.executable,
                "args": ["-m", "src.mcp_servers.company_tools_server"],
                "transport": "stdio",
            }
        },
        tool_name_prefix=True,
    )

    tools = await client.get_tools()
    company_tools = {tool.name: tool for tool in tools}

    # Test 1: Correct identity details
    valid_state = {
        "customer_id": "C1004",
        "verification_provided": {
            "postcode": "CF10 2HQ",
            "dob": "1968-01-30",
        },
    }

    valid_result = await identity_verification_node(
        valid_state, company_tools
    )

    print("\n--- Valid identity test ---")
    print(valid_result)

    assert valid_result["identity_verified"] is True
    assert valid_result["verification_token"]

    # Test 2: Incorrect identity details
    invalid_state = {
        "customer_id": "C1004",
        "verification_provided": {
            "postcode": "WRONG POSTCODE",
            "dob": "1900-01-01",
        },
    }

    invalid_result = await identity_verification_node(
        invalid_state, company_tools
    )

    print("\n--- Invalid identity test ---")
    print(invalid_result)

    assert invalid_result["identity_verified"] is False
    assert not invalid_result["verification_token"]

    print("\nBoth identity verification tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
