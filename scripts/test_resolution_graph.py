
import asyncio

from src.orchestration.graph import create_resolution_graph
from src.orchestration.mcp_runtime import open_mcp_runtime


async def main():
    async with open_mcp_runtime() as runtime:
        graph = create_resolution_graph(
            company_tools=runtime["company_tools"],
            policy_tools=runtime["policy_tools"],
        )

        print("Resolution graph compiled successfully.")

        print("\nGraph structure:")
        print(graph.get_graph().draw_ascii())


if __name__ == "__main__":
    asyncio.run(main())
