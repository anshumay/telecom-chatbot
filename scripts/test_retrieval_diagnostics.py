
from pathlib import Path

from src.policy.retriever import PolicyRetriever, tokenize

kb_dir = Path(__file__).resolve().parents[1] / "data" / "kb"

retriever = PolicyRetriever(str(kb_dir))

queries = [
    "What should a customer do before restarting their router?",
    "How do I restart a broadband router?",
    "router restart",
    "router restarting",
]

for query in queries:
    print("\n" + "=" * 70)
    print("QUERY:", query)
    print("TOKENS:", tokenize(query))

    result = retriever.search(query, top_k=5)

    for rank, item in enumerate(result["results"], start=1):
        print(
            f"{rank}. {item['document_id']} v{item['version']} "
            f"| Score: {item['score']} "
            f"| {item['title']}"
        )

    print("Abstained:", result["abstained"])
