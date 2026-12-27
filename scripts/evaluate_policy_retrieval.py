
import json
from pathlib import Path

from src.policy.retriever import PolicyRetriever


ROOT = Path(__file__).resolve().parents[1]
KB_DIR = ROOT / "data" / "kb"
EVAL_FILE = ROOT / "data" / "policy_eval.jsonl"

TOP_K = 5

# These versions must never appear in retrieval results.
SUPERSEDED_VERSIONS = {
    ("KB-001", 1),
    ("KB-002", 2),
}


def load_evaluation_set():
    with open(EVAL_FILE, "r", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def main():

    retriever = PolicyRetriever(str(KB_DIR))
    questions = load_evaluation_set()

    answerable = []
    unanswerable = []
    multi_document = []

    hits = 0
    reciprocal_ranks = []
    correct_abstentions = 0
    false_abstentions = 0
    superseded_leaks = []

    print(f"Evaluating {len(questions)} questions")
    print(f"Retrieval depth: Top {TOP_K}")

    for question in questions:

        result = retriever.search(
            question["query"],
            top_k=TOP_K,
        )

        retrieved = result["results"]

        retrieved_ids = [
            item["document_id"] for item in retrieved
        ]

        retrieved_versions = {
            (item["document_id"], item["version"])
            for item in retrieved
        }

        expected = question["expected_doc_ids"]
        should_abstain = question["should_abstain"]

        # Check for superseded documents.
        leaked = retrieved_versions.intersection(
            SUPERSEDED_VERSIONS
        )

        if leaked:
            superseded_leaks.extend(
                [(question["id"], item) for item in leaked]
            )

        if should_abstain:

            unanswerable.append(question)

            if result["abstained"]:
                correct_abstentions += 1
                status = "CORRECT ABSTENTION"
            else:
                status = "FALSE ANSWER"

        else:

            answerable.append(question)

            if len(expected) > 1:
                multi_document.append(question)

            if result["abstained"]:
                false_abstentions += 1
                status = "FALSE ABSTENTION"

            else:
                # Find the first relevant document's rank.
                relevant_rank = next(
                    (
                        rank
                        for rank, doc_id in enumerate(
                            retrieved_ids, start=1
                        )
                        if doc_id in expected
                    ),
                    None,
                )

                if relevant_rank:
                    hits += 1
                    reciprocal_ranks.append(
                        1 / relevant_rank
                    )
                    status = f"HIT at rank {relevant_rank}"
                else:
                    reciprocal_ranks.append(0)
                    status = "MISS"

        print(
            f"\n{question['id']} | {status}"
            f"\nQuery: {question['query']}"
            f"\nExpected: {expected}"
            f"\nRetrieved: {retrieved_ids}"
        )

    # Calculate metrics.
    answerable_count = len(answerable)
    unanswerable_count = len(unanswerable)

    hit_rate = (
        hits / answerable_count
        if answerable_count else 0
    )

    mrr = (
        sum(reciprocal_ranks) / answerable_count
        if answerable_count else 0
    )

    abstention_rate = (
        correct_abstentions / unanswerable_count
        if unanswerable_count else 0
    )

    # Multi-document recall: fraction of expected
    # documents retrieved across multi-document queries.
    multi_doc_recalls = []

    for question in multi_document:

        result = retriever.search(
            question["query"],
            top_k=TOP_K,
        )

        retrieved_ids = {
            item["document_id"]
            for item in result["results"]
        }

        expected = set(question["expected_doc_ids"])

        recall = len(expected.intersection(retrieved_ids)) / len(expected)

        multi_doc_recalls.append(recall)

    multi_doc_recall = (
        sum(multi_doc_recalls) / len(multi_doc_recalls)
        if multi_doc_recalls else 0
    )

    print("\n" + "=" * 55)
    print("POLICY RETRIEVAL EVALUATION REPORT")
    print("=" * 55)

    print(f"Total questions: {len(questions)}")
    print(f"Answerable questions: {answerable_count}")
    print(f"Unanswerable questions: {unanswerable_count}")

    print(f"\nHit@{TOP_K}: {hit_rate:.2%}")
    print(f"MRR: {mrr:.4f}")
    print(f"Multi-document Recall@{TOP_K}: {multi_doc_recall:.2%}")

    print(
        f"Correct abstention rate: {abstention_rate:.2%}"
    )

    print(
        f"False abstentions: {false_abstentions}"
    )

    print(
        f"Superseded document leaks: {len(superseded_leaks)}"
    )

    if superseded_leaks:
        print("Leak details:", superseded_leaks)


if __name__ == "__main__":
    main()
