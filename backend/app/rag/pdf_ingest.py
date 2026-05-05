from pathlib import Path
from typing import Any, Dict, List

from pypdf import PdfReader

from app.core.config import settings
from app.rag.vector_store import (
    delete_document_vectors,
    get_document_chunk_metadatas,
    upsert_chunks,
)


def split_text(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    text = " ".join((text or "").split())

    if not text:
        return []

    chunks = []
    start = 0
    text_length = len(text)

    while start < text_length:
        end = min(start + chunk_size, text_length)
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end == text_length:
            break

        start = max(end - chunk_overlap, start + 1)

    return chunks


def build_chunks_for_pdf(pdf_path: Path) -> List[Dict[str, Any]]:
    reader = PdfReader(str(pdf_path))
    source_mtime = pdf_path.stat().st_mtime
    chunks = []

    for page_index, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""

        page_chunks = split_text(
            page_text,
            chunk_size=settings.rag_chunk_size,
            chunk_overlap=settings.rag_chunk_overlap,
        )

        for chunk_index, chunk_text in enumerate(page_chunks):
            chunk_id = f"{pdf_path.name}:p{page_index}:c{chunk_index}"

            chunks.append({
                "id": chunk_id,
                "text": chunk_text,
                "metadata": {
                    "doc_id": pdf_path.name,
                    "title": pdf_path.name,
                    "page": page_index,
                    "chunk_index": chunk_index,
                    "source_path": str(pdf_path),
                    "source_mtime": source_mtime,
                },
            })

    return chunks


def document_needs_indexing(pdf_path: Path) -> bool:
    existing_metadatas = get_document_chunk_metadatas(pdf_path.name)

    if not existing_metadatas:
        return True

    current_mtime = pdf_path.stat().st_mtime
    existing_mtime = existing_metadatas[0].get("source_mtime")

    return existing_mtime != current_mtime


def ingest_pdf(pdf_path: Path, force: bool = False) -> Dict[str, Any]:
    if not pdf_path.exists() or not pdf_path.is_file() or pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"Not a valid PDF file: {pdf_path}")

    if not force and not document_needs_indexing(pdf_path):
        return {
            "doc_id": pdf_path.name,
            "status": "skipped",
            "reason": "already indexed and unchanged",
            "chunks": 0,
        }

    delete_document_vectors(pdf_path.name)

    chunks = build_chunks_for_pdf(pdf_path)
    inserted_count = upsert_chunks(chunks)

    return {
        "doc_id": pdf_path.name,
        "status": "indexed",
        "chunks": inserted_count,
    }


def ingest_all_pdfs(force: bool = False) -> Dict[str, Any]:
    pdf_dir = Path(settings.pdf_dir)
    pdf_dir.mkdir(parents=True, exist_ok=True)

    results = []

    for pdf_path in sorted(pdf_dir.glob("*.pdf")):
        try:
            results.append(ingest_pdf(pdf_path, force=force))
        except Exception as exc:
            results.append({
                "doc_id": pdf_path.name,
                "status": "error",
                "error": str(exc),
                "chunks": 0,
            })

    return {
        "pdf_dir": str(pdf_dir),
        "documents_found": len(results),
        "indexed": sum(1 for r in results if r["status"] == "indexed"),
        "skipped": sum(1 for r in results if r["status"] == "skipped"),
        "errors": sum(1 for r in results if r["status"] == "error"),
        "results": results,
    }