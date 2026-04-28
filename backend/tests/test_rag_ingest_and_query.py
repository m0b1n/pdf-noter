import argparse
from pathlib import Path

from app.core.config import settings
from app.rag.pdf_ingest import ingest_all_pdfs, ingest_pdf
from app.rag.retriever import retrieve_relevant_chunks
from app.rag.vector_store import get_collection


DEFAULT_QUESTIONS = [
    "What is this document mainly about?",
    "What are the most important points in this document?",
    "Give me a short summary of the document.",
]


def print_matches(question: str, matches):
    print("\n" + "=" * 90)
    print(f"QUESTION: {question}")
    print("=" * 90)

    if not matches:
        print("No matches found.")
        return

    for i, match in enumerate(matches, start=1):
        metadata = match["metadata"] or {}
        text = match["text"].replace("\n", " ")
        preview = text[:500] + ("..." if len(text) > 500 else "")

        print(f"\n[{i}] score={match.get('score')}")
        print(
            f"doc={metadata.get('doc_id')} "
            f"page={metadata.get('page')} "
            f"chunk={metadata.get('chunk_index')}"
        )
        print(preview)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--doc", help="PDF filename inside the pdfs folder")
    parser.add_argument("--force", action="store_true", help="Force rebuild vectors")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--question",
        action="append",
        help="Custom question. Can be used multiple times.",
    )

    args = parser.parse_args()

    pdf_dir = Path(settings.pdf_dir)

    print(f"PDF directory: {pdf_dir}")
    print(f"Vector DB directory: {settings.vector_db_dir}")
    print(f"Embedding model: {settings.embedding_model}")

    if args.doc:
        result = ingest_pdf(pdf_dir / args.doc, force=args.force)
        doc_id = args.doc
    else:
        result = ingest_all_pdfs(force=args.force)
        doc_id = None

    print("\nINGEST RESULT:")
    print(result)

    collection = get_collection()
    print(f"\nTotal chunks in vector DB: {collection.count()}")

    questions = args.question or DEFAULT_QUESTIONS

    for question in questions:
        matches = retrieve_relevant_chunks(
            question=question,
            doc_id=doc_id,
            top_k=args.top_k,
        )
        print_matches(question, matches)


if __name__ == "__main__":
    main()