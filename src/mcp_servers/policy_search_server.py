
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from src.policy.retriever import PolicyRetriever


# --------------------------------------------------
# 1. Initialise MCP server
# --------------------------------------------------

mcp = FastMCP("Policy Search Server")


# --------------------------------------------------
# 2. Initialise policy retriever
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KB_DIR = PROJECT_ROOT / "data" / "kb"

retriever = PolicyRetriever(str(KB_DIR))


# --------------------------------------------------
# 3. Expose policy search as an MCP tool
# --------------------------------------------------

@mcp.tool()
def search_policy(query: str, top_k: int = 5) -> dict[str, Any]:
    """
    Search the current telecom policy knowledge base.

    Returns relevant policy passages with citations.
    Abstains when no sufficiently relevant supporting
    policy passage is found.

    Args:
        query: The policy question to search for.
        top_k: Maximum number of policy passages to return.
    """

    if not query.strip():
        return {
            "query": query,
            "abstained": True,
            "reason": "Query cannot be empty.",
            "results": [],
            "citations": [],
        }

    if not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10.")

    # Call our existing retrieval layer
    response = retriever.search(
        query=query,
        top_k=top_k
    )

    # Enrich results with citation information
    results = []

    for item in response["results"]:
        citation = (
            f'{item["document_id"]} '
            f'v{item["version"]} - '
            f'{item["section"]}'
        )

        results.append({
            **item,
            "citation": citation
        })

    citations = [
        item["citation"]
        for item in results
    ]

    return {
        "query": query,
        "abstained": response["abstained"],
        "reason": response["reason"],
        "results": results,
        "citations": citations,
    }


# --------------------------------------------------
# 4. Start MCP server
# --------------------------------------------------

if __name__ == "__main__":
    mcp.run(transport="stdio")
