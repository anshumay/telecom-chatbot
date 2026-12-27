
import asyncio
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient


async def main():
    # Use the Python interpreter from the active virtual environment.
    python_executable = sys.executable

    # Configure both MCP servers.
    client = MultiServerMCPClient(
        {
            "policy": {
                "command": python_executable,
                "args": ["-m", "src.mcp_servers.policy_search_server"],
                "transport": "stdio",
            },
            "company": {
                "command": python_executable,
                "args": ["-m", "src.mcp_servers.company_tools_server"],
                "transport": "stdio",
            },
        },
        tool_name_prefix=True,
    )

    # Discover tools from both servers.
    all_tools = await client.get_tools()

    print("\nAll discovered MCP tools:")
    for tool in all_tools:
        print(f"- {tool.name}")

    # Keep audit_summary available to the runner, not the LLM.
    audit_tools = [
        tool for tool in all_tools
        if tool.name.endswith("audit_summary")
    ]

    model_tools = [
        tool for tool in all_tools
        if not tool.name.endswith("audit_summary")
    ]

    model_tool_names = {tool.name for tool in model_tools}

    # Security and exposure checks.
    assert "company_audit_summary" not in model_tool_names
    assert not any(
        "apply_service_credit" in name
        for name in model_tool_names
    )

    print("\nTools available to the LLM:")
    for tool in model_tools:
        print(f"- {tool.name}")

    print("\nAudit tools available to the runner:")
    for tool in audit_tools:
        print(f"- {tool.name}")

    # Test a real policy search through the LangChain adapter.
    policy_tool = next(
        tool for tool in model_tools
        if tool.name.endswith("search_policy")
    )

    result = await policy_tool.ainvoke(
        {
            "query": "What should a customer do before restarting their router?",
            "top_k": 3,
        }
    )

    print("\nPolicy search result:")
    print(result)

    print("\nMCP adapter integration test PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
