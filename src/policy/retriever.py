import re
from pathlib import Path

from rank_bm25 import BM25Okapi
from nltk.stem import PorterStemmer
from nltk.corpus import stopwords

from src.policy.ingestion import load_policy_documents


STEMMER = PorterStemmer()

STOP_WORDS = set(stopwords.words("english"))


PRICE_INTENT_TERMS = {
    "price", "cost", "fee", "fees", "charge", "charges",
    "charged", "pricing", "how much"
}

PRICE_EVIDENCE_TERMS = {
    "price", "cost", "fee", "fees", "charge", "charges",
    "charged", "charging", "gbp", "pound", "pounds",
    "monthly", "annually", "per month", "per year"
}

OUT_OF_SCOPE_QUERY_PHRASES = {
    "mobile roaming",
    "roaming charges",
    "international roaming",
    "sim card",
    "mobile services",
}

OUT_OF_SCOPE_QUERY_TERMS = {
    "roaming",
    "cellular",
    "handset",
}


def is_query_in_scope(query: str) -> bool:
    query_lower = query.lower()

    if any(
        phrase in query_lower
        for phrase in OUT_OF_SCOPE_QUERY_PHRASES
    ):
        return False

    query_tokens = set(tokenize(query))

    if query_tokens.intersection(OUT_OF_SCOPE_QUERY_TERMS):
        return False

    return True


def tokenize(text: str) -> list[str]:
    """
    Normalise text by:
    1. Converting to lowercase.
    2. Extracting alphanumeric tokens.
    3. Removing English stopwords.
    4. Applying stemming.
    """
    
    normalised_text = text.lower().replace("_", " ")
    raw_tokens = re.findall(r"[a-z0-9]+", normalised_text)

    normalised_tokens = [
        STEMMER.stem(token)
        for token in raw_tokens
        if token not in STOP_WORDS
    ]

    return normalised_tokens


def is_in_scope(document: dict) -> bool:
    """Exclude documents explicitly outside broadband fault scope."""

    text = document["text"].lower()

    exclusions = [
        "does not apply to broadband faults",
        "does not apply to broadband services",
    ]

    return not any(term in text for term in exclusions)



def supports_query_intent(query: str, passage: str) -> bool:
    query_lower = query.lower()
    passage_lower = passage.lower()

    # Specific pricing question: static IP
    if "static ip" in query_lower:
        static_ip_pricing_terms = [
            "static ip price",
            "static ip cost",
            "static ip fee",
            "static ip charge",
            "static ip pricing",
        ]

        return any(
            term in passage_lower
            for term in static_ip_pricing_terms
        )

    # Generic pricing questions
    asks_about_price = any(
        term in query_lower
        for term in PRICE_INTENT_TERMS
    ) or "how much" in query_lower

    if asks_about_price:
        has_price_evidence = any(
            term in passage_lower
            for term in PRICE_EVIDENCE_TERMS
        )

        if not has_price_evidence:
            return False

    return True




class PolicyRetriever:

    def __init__(self, kb_dir: str):

        self.documents = load_policy_documents(kb_dir)

        if not self.documents:
            raise ValueError("No current policy documents found.")

        # Build three separate BM25 indexes.
        self.title_corpus = [
            tokenize(doc["title"])
            for doc in self.documents
        ]

        self.section_corpus = [
            tokenize(doc["section"])
            for doc in self.documents
        ]

        self.body_corpus = [
            tokenize(doc["text"])
            for doc in self.documents
        ]

        self.title_bm25 = BM25Okapi(self.title_corpus)
        self.section_bm25 = BM25Okapi(self.section_corpus)
        self.body_bm25 = BM25Okapi(self.body_corpus)

        # Experimental field weights.
        self.title_weight = 3.0
        self.section_weight = 2.0
        self.body_weight = 1.0

    def search(
        self,
        query: str,
        top_k: int = 5,
        min_score: float = 0.0,
    ) -> dict:

        query_tokens = tokenize(query)

        if not query_tokens:
            return {
                "results": [],
                "abstained": True,
                "reason": "Empty or invalid query."
            }
        
        if not is_query_in_scope(query):
            return {
                "results": [],
                "abstained": True,
                "reason": "Query is outside the supported broadband fault scope."
            }

        # Calculate scores independently for each field.
        title_scores = self.title_bm25.get_scores(query_tokens)
        section_scores = self.section_bm25.get_scores(query_tokens)
        body_scores = self.body_bm25.get_scores(query_tokens)

        # Combine field-specific scores.
        combined_scores = (
            self.title_weight * title_scores
            + self.section_weight * section_scores
            + self.body_weight * body_scores
        )

        ranked_indices = sorted(
            range(len(combined_scores)),
            key=lambda i: combined_scores[i],
            reverse=True,
        )

        results = []

        for index in ranked_indices:

            score = float(combined_scores[index])

            if score <= 0 or score < min_score:
                continue

            doc = self.documents[index]

            if not is_in_scope(doc):
                continue

            if not supports_query_intent(query, doc["text"]):
                continue

            results.append({
                "document_id": doc["document_id"],
                "version": doc["version"],
                "title": doc["title"],
                "section": doc["section"],
                "text": doc["text"],
                "score": round(score, 4),
            })

            if len(results) >= top_k:
                break

        abstained = len(results) == 0

        return {
            "results": results,
            "abstained": abstained,
            "reason": (
                "No sufficiently relevant supporting passage found."
                if abstained else None
            )
        }



if __name__ == "__main__":

    kb_dir = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "kb"
    )

    retriever = PolicyRetriever(str(kb_dir))

    queries = [
        "How do I restart a broadband router?",
        "What is the service credit for a standard customer?",
        "When can I book an engineer?",
        "What is the price of a static IP?",
    ]

    for query in queries:

        print(f"\nQUERY: {query}")

        response = retriever.search(query, top_k=3)

        for result in response["results"]:

            print(
                result["document_id"],
                result["version"],
                result["section"],
                result["score"],
            )

            print(result["text"])

        print("Abstained:", response["abstained"])
        print("Reason:", response["reason"])
