
from pathlib import Path

import pytest

from src.policy.retriever import PolicyRetriever


@pytest.fixture(scope="module")
def retriever():
    project_root = Path(__file__).resolve().parents[1]
    kb_dir = project_root / "data" / "kb"

    return PolicyRetriever(str(kb_dir))


def test_router_restart_retrieves_current_policy(retriever):
    response = retriever.search(
        "How do I restart a broadband router?"
    )

    assert response["abstained"] is False
    assert response["results"]

    top_result = response["results"][0]

    assert top_result["document_id"] == "KB-001"
    assert top_result["version"] == 2


def test_service_credit_retrieves_current_policy(retriever):
    response = retriever.search(
        "What is the service credit for a standard customer?"
    )

    assert response["abstained"] is False
    assert response["results"]

    top_result = response["results"][0]

    assert top_result["document_id"] == "KB-002"
    assert top_result["version"] == 3


def test_engineer_booking_retrieves_line_test_guidance(retriever):
    response = retriever.search(
        "When can I book an engineer?"
    )

    assert response["abstained"] is False

    retrieved_ids = [
        result["document_id"]
        for result in response["results"]
    ]

    assert "KB-007" in retrieved_ids


def test_unsupported_static_ip_pricing_abstains(retriever):
    response = retriever.search(
        "What is the price of a static IP?"
    )

    assert response["abstained"] is True
    assert response["results"] == []
    assert response["reason"] is not None


def test_superseded_policies_are_never_retrieved(retriever):
    queries = [
        "How do I restart a broadband router?",
        "What is the service credit for a standard customer?",
    ]

    for query in queries:
        response = retriever.search(query)

        for result in response["results"]:
            assert not (
                result["document_id"] == "KB-001"
                and result["version"] == "1"
            )

            assert not (
                result["document_id"] == "KB-002"
                and result["version"] == "2"
            )

def test_mobile_roaming_question_abstains(retriever):
    result = retriever.search(
        "What are the mobile roaming charges in EU countries?"
    )

    assert result["abstained"] is True
    assert result["results"] == []
