
from src.orchestration.graph import create_resolution_graph


class FakeTool:
    """Placeholder tools for testing graph construction."""

    async def ainvoke(self, args):
        return {}


company_tools = {
    "company_verify_identity": FakeTool(),
    "company_get_customer_profile": FakeTool(),
    "company_check_area_outage": FakeTool(),
    "company_run_line_test": FakeTool(),
}

policy_tools = {
    "policy_search_policy": FakeTool(),
}

graph = create_resolution_graph(
    company_tools=company_tools,
    policy_tools=policy_tools,
)

print("Graph compiled successfully!")
print("Graph nodes:", list(graph.get_graph().nodes.keys()))
print("Graph edges:", list(graph.get_graph().edges))
