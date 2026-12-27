
import asyncio

from src.orchestration.mcp_runtime import open_mcp_runtime
from src.orchestration.nodes import normalise_tool_response


async def main():
    async with open_mcp_runtime() as runtime:

        company_tools = runtime["company_tools"]
        policy_tools = runtime["policy_tools"]
        audit_tool = runtime["audit_tool"]

        print("\nCompany tools:")
        for name in sorted(company_tools):
            print("-", name)

        print("\nPolicy tools:")
        for name in sorted(policy_tools):
            print("-", name)

        # Verify privileged tools are not exposed.
        assert "company_apply_service_credit" not in company_tools
        assert "company_audit_summary" not in company_tools

        # Verify the audit tool is available separately.
        assert audit_tool.name == "audit_summary"

        print("\nTesting identity verification...")

        verification_raw = await company_tools["company_verify_identity"].ainvoke(
    {
        "customer_id": "C1001",
        "postcode": "MK9 3AB",
        "last_bill_gbp": 62.4,
    }
)

        verification = normalise_tool_response(verification_raw)

        print("\nNormalised verification:", verification)

        assert verification["verified"] is True
        token = verification["verification_token"]

        print("Identity verified successfully.")

        print("\nTesting profile retrieval using the same session...")

        profile_raw = await company_tools["company_get_customer_profile"].ainvoke(
            {
                "customer_id": "C1001",
                "verification_token": token,
            }
        )

        profile = normalise_tool_response(profile_raw)

        print("Customer profile:", profile)
        print("Customer area:", profile["area"])

        print("\nTesting policy search...")

        policy_result = await policy_tools[
            "policy_search_policy"
        ].ainvoke(
            {
                "query": "How do I restart a broadband router?",
                "top_k": 3,
            }
        )

        print("Policy search completed.")

        print("\nTesting runner-only audit access...")

        audit_raw = await audit_tool.ainvoke({})
        audit_result = normalise_tool_response(audit_raw)

        print("Audit summary:", audit_result)

        print("\nMCP runtime test PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
