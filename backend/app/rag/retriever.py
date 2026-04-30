from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.rag.keyword_search import bm25_search_chunks
from app.rag.reranker import rerank_chunks
from app.rag.vector_store import query_vectors


def reciprocal_rank_fusion(
    vector_chunks: List[Dict[str, Any]],
    keyword_chunks: List[Dict[str, Any]],
    rrf_k: int = 60,
) -> List[Dict[str, Any]]:
    fused = {}

    def add_chunks(chunks: List[Dict[str, Any]], source_name: str):
        for rank, chunk in enumerate(chunks, start=1):
            chunk_id = chunk["id"]

            if chunk_id not in fused:
                fused[chunk_id] = dict(chunk)
                fused[chunk_id]["rrf_score"] = 0.0
                fused[chunk_id]["retrieval_sources"] = []

            fused[chunk_id]["rrf_score"] += 1.0 / (rrf_k + rank)
            fused[chunk_id]["retrieval_sources"].append(source_name)

            if source_name == "vector":
                fused[chunk_id]["vector_rank"] = rank
                fused[chunk_id]["score"] = chunk.get("score")

            if source_name == "bm25":
                fused[chunk_id]["bm25_rank"] = rank
                fused[chunk_id]["keyword_score"] = chunk.get("keyword_score")

    add_chunks(vector_chunks, "vector")
    add_chunks(keyword_chunks, "bm25")

    results = list(fused.values())

    results.sort(
        key=lambda item: item["rrf_score"],
        reverse=True,
    )

    return results

def retrieve_relevant_chunks(
    question: str,
    doc_id: Optional[str] = None,
    top_k: int = 5,
    use_vector_search: bool = True,
    use_keyword_search: bool = False,
    use_reranker: bool = False,
) -> List[Dict[str, Any]]:
    candidate_k = max(settings.reranker_candidate_k, top_k)

    vector_candidates = []

    if use_vector_search:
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

    if use_vector_search and use_keyword_search:
        candidates = reciprocal_rank_fusion(
            vector_chunks=vector_candidates,
            keyword_chunks=keyword_candidates,
            rrf_k=settings.rrf_k,
        )
    elif use_keyword_search:
        candidates = keyword_candidates
    else:
        candidates = vector_candidates

    # Keep reranker input controlled
    candidates = candidates[:candidate_k]

    if use_reranker and settings.reranker_enabled:
        return rerank_chunks(
            question=question,
            chunks=candidates,
            final_k=top_k,
        )

    return candidates[:top_k]