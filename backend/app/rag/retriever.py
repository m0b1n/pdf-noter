from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.rag.reranker import rerank_chunks
from app.rag.vector_store import query_vectors


def retrieve_relevant_chunks(
    question: str,
    doc_id: Optional[str] = None,
    top_k: int = 5,
    use_reranker: bool = True,
) -> List[Dict[str, Any]]:
    if use_reranker and settings.reranker_enabled:
        candidate_k = max(settings.reranker_candidate_k, top_k)

        candidates = query_vectors(
            question=question,
            doc_id=doc_id,
            top_k=candidate_k,
        )

        return rerank_chunks(
            question=question,
            chunks=candidates,
            final_k=top_k,
        )

    return query_vectors(
        question=question,
        doc_id=doc_id,
        top_k=top_k,
    )