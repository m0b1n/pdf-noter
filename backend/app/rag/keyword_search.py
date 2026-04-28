import re
from functools import lru_cache
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi

from app.rag.vector_store import get_collection


def normalize_text(text):
    return (
        text.lower()
        .replace("ﬁ","fi")
        .replace("ﬂ","fl")
    )


def tokenize(text):
    return re.findall(r"[a-zA-Z']+", normalize_text(text))


@lru_cache(maxsize=8)
def build_bm25(doc_id=None):
    collection = get_collection()

    where = {"doc_id": doc_id} if doc_id else None

    result = collection.get(
        where=where,
        include=["documents","metadatas"]
    )

    docs = result["documents"]
    ids = result["ids"]
    metadatas = result["metadatas"]

    corpus = [
        tokenize(doc)
        for doc in docs
    ]

    bm25 = BM25Okapi(corpus)

    return bm25, ids, docs, metadatas


def bm25_search_chunks(
    question: str,
    doc_id: Optional[str]=None,
    top_k: int=30,
) -> List[Dict[str,Any]]:

    bm25, ids, docs, metadatas = build_bm25(doc_id)

    query_tokens = tokenize(question)

    scores = bm25.get_scores(query_tokens)

    ranked = sorted(
        range(len(scores)),
        key=lambda i: scores[i],
        reverse=True
    )[:top_k]

    matches=[]

    for i in ranked:
        matches.append(
            {
                "id": ids[i],
                "text": docs[i],
                "metadata": metadatas[i],
                "keyword_score": float(scores[i]),
            }
        )

    return matches