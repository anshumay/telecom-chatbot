
from contextlib import asynccontextmanager
from pathlib import Path
import sys
import os

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def create_mcp_client():
    """Configure the company and policy MCP servers."""

    return MultiServerMCPClient(
        {
            "policy": {
                "command": sys.executable,
                "args": ["-m", "src.mcp_servers.policy_search_server"],
                "transport": "stdio",
                "cwd": str(PROJECT_ROOT),
            },
            "company": {
                "command": sys.executable,
                "args": ["-m", "src.mcp_servers.company_tools_server"],
                "transport": "stdio",
                "cwd": str(PROJECT_ROOT),
                "env": {
                    "BACKEND_FLAKY_BOOKING": os.environ.get("BACKEND_FLAKY_BOOKING", "")
                },
            },
        },
        tool_name_prefix=True,
    )


@asynccontextmanager
async def open_mcp_runtime():
    """
    Keep both MCP sessions alive while the caller processes cases.

    The audit tool is returned separately and must never be passed
    to the LLM.
    """

    client = create_mcp_client()

    async with client.session("company") as company_session:
        async with client.session("policy") as policy_session:

            company_mcp_tools = await load_mcp_tools(company_session)
            policy_mcp_tools = await load_mcp_tools(policy_session)

            # Prefix dictionary keys to avoid collisions between servers.
            company_tools = {
                f"company_{tool.name}": tool
                for tool in company_mcp_tools
                if tool.name != "audit_summary"
            }

            policy_tools = {
                f"policy_{tool.name}": tool
                for tool in policy_mcp_tools
            }

            # Keep audit access separate from graph/model tools.
            audit_tool = next(
                (
                    tool for tool in company_mcp_tools
                    if tool.name == "audit_summary"
                ),
                None,
            )

            if audit_tool is None:
                raise RuntimeError(
                    "Company MCP server did not expose audit_summary."
                )

            # Defensive exposure checks.
            if any("apply_service_credit" in name for name in company_tools):
                raise RuntimeError(
                    "Unsafe tool exposure: apply_service_credit found."
                )

            if "company_verify_identity" not in company_tools:
                raise RuntimeError(
                    "Company MCP server is missing verify_identity."
                )

            if "policy_search_policy" not in policy_tools:
                raise RuntimeError(
                    "Policy MCP server is missing search_policy."
                )

            yield {
                "company_tools": company_tools,
                "policy_tools": policy_tools,
                "audit_tool": audit_tool,
            }
