
import asyncio
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


PROJECT_ROOT = Path(__file__).resolve().parents[1]


async def main():

    # 1. Configure how the MCP client launches the server
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp_servers.policy_search_server"],
        cwd=str(PROJECT_ROOT),
    )

    # 2. Establish communication over stdio
    async with stdio_client(server_params) as (read, write):

        # 3. Create an MCP client session
        async with ClientSession(read, write) as session:

            # 4. Initialize the MCP connection
            await session.initialize()
            print("\nMCP connection established!")

            # 5. Discover available tools
            tools_response = await session.list_tools()

            print("\nAvailable MCP tools:")
            for tool in tools_response.tools:
                print(f"- {tool.name}: {tool.description}")

            # 6. Invoke search_policy
            print("\nTesting supported query:")

            result = await session.call_tool(
                "search_policy",
                {
                    "query": "How do I restart a broadband router?",
                    "top_k": 3,
                },
            )

            print(result)

            # 7. Test an unsupported query
            print("\nTesting unsupported query:")

            result = await session.call_tool(
                "search_policy",
                {
                    "query": "What is the price of a static IP?",
                    "top_k": 3,
                },
            )

            print(result)


if __name__ == "__main__":
    asyncio.run(main())
