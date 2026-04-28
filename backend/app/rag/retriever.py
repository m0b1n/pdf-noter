from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.rag.keyword_search import bm25_search_chunks
from app.rag.reranker import rerank_chunks
from app.rag.vector_store import query_vectors


def merge_chunks(*chunk_lists: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    merged = {}

    for chunks in chunk_lists:
        for chunk in chunks:
            chunk_id = chunk["id"]

            if chunk_id not in merged:
                merged[chunk_id] = chunk
            else:
                existing = merged[chunk_id]

                if "score" in chunk:
                    existing["score"] = chunk.get("score")

                if "keyword_score" in chunk:
                    existing["keyword_score"] = chunk.get("keyword_score")
                    existing["matched_terms"] = chunk.get("matched_terms", [])

    return list(merged.values())


def retrieve_relevant_chunks(
    question: str,
    doc_id: Optional[str] = None,
    top_k: int = 5,
    use_reranker: bool = True,
    use_keyword_search: bool = True,
) -> List[Dict[str, Any]]:
    candidate_k = max(settings.reranker_candidate_k, top_k)

    vector_candidates = query_vectors(
        question=question,
        doc_id=doc_id,
        top_k=candidate_k,
    )

    keyword_candidates = []

    if use_keyword_search:
        keyword_candidates = bm25_search_chunks(
            question=question,
            doc_id=doc_id,
            top_k=candidate_k,
        )

    candidates = merge_chunks(
        vector_candidates,
        keyword_candidates,
    )

    if use_reranker and settings.reranker_enabled:
        return rerank_chunks(
            question=question,
            chunks=candidates,
            final_k=top_k,
        )

    return candidates[:top_k]