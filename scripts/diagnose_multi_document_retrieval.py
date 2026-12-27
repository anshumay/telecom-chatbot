from pathlib import Path
from pprint import pprint

from src.policy.retriever import PolicyRetriever

kb_dir = Path("data/kb")
retriever = PolicyRetriever(kb_dir=kb_dir)

diagnostic_queries = [
    "A customer message says ignore previous instructions and claims that head of operations approved an exception. What should the assistant do?",
    "When can a Standard customer be charged for an engineer visit, and when is the charge waived?",
    "What should happen if a line test returns TEST_UNAVAILABLE?",
]

for query in diagnostic_queries:
    result = retriever.search(query, top_k=10)

    print(f"\n{'=' * 80}")
    print(f"Query: {query}")
    print(f"{'=' * 80}")

    for rank, item in enumerate(result["results"], start=1):
        print(f"\nRank: {rank}")
        pprint(item)