from pathlib import Path
import argparse

from app.core.config import settings
from app.rag.retriever import retrieve_relevant_chunks
from app.rag.vector_store import get_collection


TEST_CASES = [
    {
        "question": "What are the five constant factors in war?",
        "expected_keywords": [
            "Moral Law",
            "Heaven",
            "Earth",
            "Commander",
            "Method",
        ],
    },
    {
        "question":"What does Sun Tzu say about all warfare?",
        "expected_keywords":[
            "warfare",
            "deception"
        ]
    },
    {
        "question": "What does Sun Tzu say about supreme excellence?",
        "expected_keywords": [
            "supreme excellence",
            "breaking the enemy's resistance",
            "without fighting",
        ],
    },
    {
        "question": "What are the five essentials for victory?",
        "expected_keywords": [
            "five essentials for victory",
            "when to fight",
            "when not to fight",
        ],
    },
    {
        "question": "What does the book say about using spies?",
        "expected_keywords": [
            "spies",
            "foreknowledge",
            "agents",
        ],
    },
]

def normalize_text(text: str) -> str:
    return (
        text.lower()
        .replace("ﬁ", "fi")
        .replace("ﬂ", "fl")
        .replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("–", "-")
        .replace("—", "-")
    )

def evaluate_keywords(matches, expected_keywords):
    results = {}

    for k in [1, 3, 5]:
        top_matches = matches[:k]

        combined_text = normalize_text(
            " ".join(match["text"] for match in top_matches)
        )

        found = [
            keyword for keyword in expected_keywords
            if normalize_text(keyword) in combined_text
        ]

        missing = [
            keyword for keyword in expected_keywords
            if normalize_text(keyword) not in combined_text
        ]

        results[f"hit@{k}"] = len(found) > 0
        results[f"found@{k}"] = found
        results[f"missing@{k}"] = missing

    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reranker", action="store_true")
    parser.add_argument("--bm25-only", action="store_true")
    parser.add_argument("--keyword", action="store_true")
    args = parser.parse_args()
    pdf_dir = Path(settings.pdf_dir)
    doc_id = "ArtOfWar.pdf"

    print(f"PDF directory: {pdf_dir}")
    print(f"Vector DB directory: {settings.vector_db_dir}")
    print(f"Embedding model: {settings.embedding_model}")

    collection = get_collection()
    print(f"\nTotal chunks in vector DB: {collection.count()}")

    total = len(TEST_CASES)
    hit_1 = 0
    hit_3 = 0
    hit_5 = 0
    hit_10 = 0
    hit_25 = 0

    for test_case in TEST_CASES:
        question = test_case["question"]
        expected_keywords = test_case["expected_keywords"]

        matches = retrieve_relevant_chunks(
            question=question,
            doc_id=doc_id,
            top_k=5,
            use_vector_search=not args.bm25_only,
            use_keyword_search=args.keyword or args.bm25_only,
            use_reranker=args.reranker,
        )

        evaluation = evaluate_keywords(matches, expected_keywords)

        if evaluation["hit@1"]:
            hit_1 += 1
        if evaluation["hit@3"]:
            hit_3 += 1
        if evaluation["hit@5"]:
            hit_5 += 1
        # if evaluation["hit@10"]:
        #     hit_10 += 1
        # if evaluation["hit@25"]:
        #     hit_25 += 1

        print("\n" + "=" * 80)
        print(f"QUESTION: {question}")
        print(f"EXPECTED: {expected_keywords}")
        print("-" * 80)
        print(f"Hit@1: {evaluation['hit@1']}")
        print(f"Hit@3: {evaluation['hit@3']}")
        print(f"Hit@5: {evaluation['hit@5']}")
        # print(f"Hit@10: {evaluation['hit@10']}")
        # print(f"Hit@25: {evaluation['hit@25']}")
        print(f"Found@5: {evaluation['found@5']}")
        print(f"Missing@5: {evaluation['missing@5']}")

        print("\nTop retrieved chunks:")
        for index, match in enumerate(matches, start=1):
            metadata = match["metadata"] or {}
            preview = match["text"][:300].replace("\n", " ")

            print(
                f"\n[{index}] "
                f"vector_score={match.get('score')} "
                f"keyword_score={match.get('keyword_score')} "
                f"rrf_score={match.get('rrf_score')} "
                f"rerank_score={match.get('rerank_score')} "
                f"vector_rank={match.get('vector_rank')} "
                f"bm25_rank={match.get('bm25_rank')} "
                f"sources={match.get('retrieval_sources')} "
                f"page={metadata.get('page')} "
                f"chunk={metadata.get('chunk_index')}"
            )
            print(preview)

    print("\n" + "=" * 80)
    print("FINAL RETRIEVAL QUALITY")
    print("=" * 80)
    print(f"Hit@1: {hit_1}/{total} = {hit_1 / total:.2%}")
    print(f"Hit@3: {hit_3}/{total} = {hit_3 / total:.2%}")
    print(f"Hit@5: {hit_5}/{total} = {hit_5 / total:.2%}")
    # print(f"Hit@10: {hit_10}/{total} = {hit_10 / total:.2%}")
    # print(f"Hit@25: {hit_25}/{total} = {hit_25 / total:.2%}")

if __name__ == "__main__":
    main()