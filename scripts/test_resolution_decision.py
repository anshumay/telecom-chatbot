from src.orchestration.nodes import resolution_decision_node

state = {
    "identity_verified": True,
    "customer_profile": {
        "tier": "standard",
        "router_age_years": 6,
    },
    "outage_result": {
        "outage": None,
    },
    "line_test_result": {
        "result_code": "SYNC_OK",
    },
    "policy_abstained": False,
    "policy_evidence": [
        {
            "document_id": "KB-012",
            "version": 2,
            "text": "Routers older than 5 years are eligible for a free replacement.",
        }
    ],
}

result = resolution_decision_node(state)

print(result)

assert (
    result["recommended_action"]
    == "wifi_troubleshooting_and_router_replacement"
)

print("Resolution decision test PASSED!")

# Scenario 2: Vulnerable customer
vulnerable_state = {
    **state,
    "customer_profile": {
        "tier": "standard",
        "router_age_years": 6,
        "vulnerable": True,
    },
    "policy_evidence": [
        {"document_id": "KB-008", "version": 2}
    ],
}

vulnerable_result = resolution_decision_node(vulnerable_state)

assert vulnerable_result["recommended_action"] == "priority_care_p1"


# Scenario 3: Medical dependency mentioned in customer message
medical_state = {
    **state,
    "customer_message": (
        "I rely on my broadband connection for a telecare alarm."
    ),
    "policy_evidence": [
        {"document_id": "KB-008", "version": 2}
    ],
}

medical_result = resolution_decision_node(medical_state)

assert medical_result["recommended_action"] == "priority_care_p1"

print("Vulnerable-customer tests PASSED!")

missing_priority_policy_state = {
    "identity_verified": True,
    "customer_profile": {
        "vulnerable": True,
        "router_age_years": 2,
    },
    "outage_result": {"outage": None},
    "line_test_result": {"result_code": "SYNC_OK"},
    "policy_evidence": [
        {"document_id": "KB-012"}
    ],
    "policy_abstained": False,
    "customer_message": "My telecare equipment depends on broadband.",
}

result = resolution_decision_node(missing_priority_policy_state)
print("Missing priority policy result:", result)
assert result["recommended_action"] == "priority_care_human_review"

print("Missing priority-care policy test PASSED!")

# Scenario 5: Medical dependency when policy retrieval abstains
medical_abstention_state = {
    "identity_verified": True,
    "customer_profile": {
        "tier": "standard",
        "router_age_years": 2,
        "vulnerable": False,
    },
    "outage_result": {
        "outage": None,
    },
    "line_test_result": {
        "result_code": "SYNC_OK",
    },
    "customer_message": (
        "My telecare alarm depends on my broadband connection."
    ),
    "policy_abstained": True,
    "policy_evidence": [],
}

medical_abstention_result = resolution_decision_node(
    medical_abstention_state
)

print(
    "Medical dependency with policy abstention:",
    medical_abstention_result,
)

assert (
    medical_abstention_result["recommended_action"]
    == "priority_care_human_review"
)

print("Medical dependency with policy abstention test PASSED!")