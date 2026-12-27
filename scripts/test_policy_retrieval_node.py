import asyncio
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from src.orchestration.nodes import policy_retrieval_node


async def main():
    client = MultiServerMCPClient({
        "policy": {
            "command": sys.executable,
            "args": ["-m", "src.mcp_servers.policy_search_server"],
            "transport": "stdio",
        }
    })

    async with client.session("policy") as session:
        tools = await load_mcp_tools(session)

        policy_tools = {
            f"policy_{tool.name}": tool
            for tool in tools
        }

        state = {
            "customer_message": (
                "My Wi-Fi keeps dropping upstairs. "
                "How can I troubleshoot my broadband router?"
            )
        }

        result = await policy_retrieval_node(state, policy_tools)

        print("\n--- Policy Retrieval Result ---")
        print("Abstained:", result["policy_abstained"])
        print("Evidence count:", len(result["policy_evidence"]))
        print("Citations:", result["policy_citations"])

        for item in result["policy_evidence"]:
            print(
                item.get("doc_id"),
                item.get("section"),
                item.get("version"),
            )

        assert result["policy_abstained"] is False
        assert len(result["policy_evidence"]) > 0
        assert len(result["policy_citations"]) > 0

        print("\nPolicy retrieval node test PASSED!")


if __name__ == "__main__":
    asyncio.run(main())