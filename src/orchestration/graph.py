
from langgraph.graph import StateGraph, START, END

from src.agents.state import ResolutionState

from src.orchestration.nodes import (
    identity_verification_node,
    customer_diagnostics_node,
    policy_retrieval_node,
    resolution_decision_node,
    line_test_retry_node,
    execute_appointment_action,
    execute_ticket_escalation_action,
)


def create_resolution_graph(company_tools, policy_tools):
    """
    Build the telecom fault-resolution workflow.

    MCP tools are injected into the graph so that the caller
    controls their connection lifecycle.
    """

    builder = StateGraph(ResolutionState)

    # Node wrappers inject the appropriate MCP tools.
    async def verify_identity(state):
        return await identity_verification_node(
            state, company_tools
        )

    async def run_diagnostics(state):
        return await customer_diagnostics_node(
            state, company_tools
        )

    async def retrieve_policy(state):
        return await policy_retrieval_node(
            state, policy_tools
        )

    async def retry_line_test(state):
        return await line_test_retry_node(
            state, company_tools
        )

    async def execute_appointment(state):
        return await execute_appointment_action(
            state, company_tools
        )

    async def execute_ticket_escalation(state):
        return await execute_ticket_escalation_action(
            state, company_tools
        )

    # Register workflow nodes.
    builder.add_node("identity_verification", verify_identity)
    builder.add_node("customer_diagnostics", run_diagnostics)
    builder.add_node("policy_retrieval", retrieve_policy)
    builder.add_node("resolution_decision", resolution_decision_node)
    builder.add_node("line_test_retry", retry_line_test)
    builder.add_node("appointment_execution", execute_appointment)
    builder.add_node("ticket_escalation_execution", execute_ticket_escalation)

    # Define the main workflow.
    builder.add_edge(START, "identity_verification")

    # Route based on identity verification.
    def route_after_identity(state):
        if state.get("identity_verified"):
            return "continue"
        return "stop"

    builder.add_conditional_edges(
        "identity_verification",
        route_after_identity,
        {
            "continue": "customer_diagnostics",
            "stop": END,
        },
    )

    builder.add_edge("customer_diagnostics", "policy_retrieval")
    builder.add_edge("policy_retrieval", "resolution_decision")

    # Route after resolution decision.
    def route_after_decision(state):
        action = state.get("recommended_action")

        if action == "retry_line_test":
            return "retry"

        if action == "offer_engineer_appointment":
            return "appointment"

        if action in {
            "raise_p3_ticket_for_tier2",
            "priority_care_p1",
            "priority_care_human_review",
            "billing_dispute",
        }:
            return "ticket_escalation"

        return "finish"

    builder.add_conditional_edges(
        "resolution_decision",
        route_after_decision,
        {
            "retry": "line_test_retry",
            "appointment": "appointment_execution",
            "ticket_escalation": "ticket_escalation_execution",
            "finish": END,
        },
    )


    # After retry, evaluate the updated line-test result.
    builder.add_edge("line_test_retry", "resolution_decision")
    builder.add_edge("appointment_execution", END)
    builder.add_edge("ticket_escalation_execution", END)

    return builder.compile()
