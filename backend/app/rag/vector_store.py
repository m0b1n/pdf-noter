from pathlib import Path
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.api.models.Collection import Collection

from app.core.config import settings
from app.rag.embedder import embed_texts

COLLECTION_NAME = "pdf_chunks"


def get_collection() -> Collection:
    Path(settings.vector_db_dir).mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=settings.vector_db_dir)

    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

def get_chunks_by_page_window(
    doc_id: str,
    page: int,
    start_chunk: int,
    end_chunk: int,
) -> List[Dict[str, Any]]:
    collection = get_collection()

    result = collection.get(
        where={"doc_id": doc_id},
        include=["documents", "metadatas"],
    )

    ids = result.get("ids", [])
    documents = result.get("documents", [])
    metadatas = result.get("metadatas", [])

    matches = []

    for item_id, text, metadata in zip(ids, documents, metadatas):
        if not metadata:
            continue

        if metadata.get("doc_id") != doc_id:
            continue

        if int(metadata.get("page", -1)) != int(page):
            continue

        chunk_index = int(metadata.get("chunk_index", -1))

        if start_chunk <= chunk_index <= end_chunk:
            matches.append({
                "id": item_id,
                "text": text,
                "metadata": metadata,
            })

    matches.sort(
        key=lambda item: int(item["metadata"].get("chunk_index", 0))
    )

    return matches

def get_document_chunk_metadatas(doc_id: str) -> List[Dict[str, Any]]:
    collection = get_collection()
    result = collection.get(where={"doc_id": doc_id}, include=["metadatas"])
    return result.get("metadatas") or []


def delete_document_vectors(doc_id: str) -> None:
    collection = get_collection()
    collection.delete(where={"doc_id": doc_id})


def upsert_chunks(chunks: List[Dict[str, Any]]) -> int:
    if not chunks:
        return 0

    collection = get_collection()

    texts = [chunk["text"] for chunk in chunks]
    embeddings = embed_texts(texts)

    collection.upsert(
        ids=[chunk["id"] for chunk in chunks],
        documents=texts,
        metadatas=[chunk["metadata"] for chunk in chunks],
        embeddings=embeddings,
    )

    return len(chunks)


def query_vectors(
    question: str,
    doc_id: Optional[str] = None,
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    collection = get_collection()
    query_embedding = embed_texts([question])[0]

    where = {"doc_id": doc_id} if doc_id else None

    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]
    ids = result.get("ids", [[]])[0]

    matches = []

    for item_id, text, metadata, distance in zip(ids, documents, metadatas, distances):
        matches.append({
            "id": item_id,
            "text": text,
            "metadata": metadata,
            "distance": distance,
            "score": 1 - distance if distance is not None else None,
        })

    return matches