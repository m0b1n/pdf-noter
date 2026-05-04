import json
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.chat import ChatMessage, ChatSession
from app.rag.llm import ask_local_llm
from app.rag.retriever import retrieve_relevant_chunks, expand_retrieved_chunks


def get_or_create_chat_session(
    db: Session,
    session_id: Optional[str],
    document_id: Optional[str],
) -> ChatSession:
    if session_id:
        existing = db.get(ChatSession, session_id)
        if existing:
            return existing

    new_session = ChatSession(
        id=str(uuid.uuid4()),
        document_id=document_id,
        title="PDF Chat",
    )

    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    return new_session


def save_chat_message(
    db: Session,
    session_id: str,
    role: str,
    content: str,
    sources: Optional[List[Dict[str, Any]]] = None,
) -> ChatMessage:
    message = ChatMessage(
        session_id=session_id,
        role=role,
        content=content,
        sources_json=json.dumps(sources) if sources else None,
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


def get_recent_chat_history(
    db: Session,
    session_id: str,
    limit: int,
) -> List[ChatMessage]:
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
        .all()
    )

    return list(reversed(messages))


def format_chat_history(messages: List[ChatMessage]) -> str:
    if not messages:
        return "No previous conversation is available."

    lines = []

    for message in messages:
        role = "User" if message.role == "user" else "Assistant"
        lines.append(f"{role}: {message.content}")

    return "\n".join(lines)


def serialize_sources(chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sources = []

    for chunk in chunks:
        metadata = chunk.get("metadata") or {}

        sources.append(
            {
                "doc_id": metadata.get("doc_id"),
                "page": metadata.get("page"),
                "chunk_index": metadata.get("chunk_index"),
                "text": chunk.get("text"),
                "vector_score": chunk.get("score"),
                "keyword_score": chunk.get("keyword_score"),
                "rrf_score": chunk.get("rrf_score"),
                "vector_rank": chunk.get("vector_rank"),
                "bm25_rank": chunk.get("bm25_rank"),
                "retrieval_sources": chunk.get("retrieval_sources"),
            }
        )

    return sources


def format_pdf_context(chunks: List[Dict[str, Any]]) -> str:
    if not chunks:
        return "No relevant PDF context was found."

    parts = []

    for index, chunk in enumerate(chunks, start=1):
        metadata = chunk.get("metadata") or {}

        doc_id = metadata.get("doc_id", "unknown document")
        page = metadata.get("page", "unknown page")
        chunk_index = metadata.get("chunk_index", "unknown chunk")
        text = chunk.get("text", "")

        parts.append(
            f"[Source {index}]\n"
            f"Document: {doc_id}\n"
            f"Page: {page}\n"
            f"Chunk: {chunk_index}\n"
            f"Text:\n{text}"
        )

    return "\n\n".join(parts)


def build_rag_prompt(
    current_message: str,
    recent_history: List[ChatMessage],
    chunks: List[Dict[str, Any]],
) -> str:
    history_text = format_chat_history(recent_history)
    pdf_context = format_pdf_context(chunks)

    return f"""
You are a helpful PDF assistant.

You must answer using the provided PDF context whenever the question is about the document.
Use the recent conversation only to understand follow-up questions and user intent.

Rules:
- If the PDF context contains the answer, answer from the PDF context.
- If the PDF context only contains part of a list, do not guess the missing items. Say exactly which items are present in the provided context and say that the remaining items were not retrieved.
- Do not invent facts.
- Do not pretend to remember information unless it appears in the recent conversation.
- When useful, mention page numbers from the sources.
- Keep the answer clear and concise.

Recent conversation:
{history_text}

PDF context:
{pdf_context}

Current user message:
{current_message}

Answer:
""".strip()


def answer_chat_message(
    db: Session,
    message: str,
    document_id: Optional[str],
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    if not document_id:
        raise ValueError("document_id is required for PDF chat.")

    session = get_or_create_chat_session(
        db=db,
        session_id=session_id,
        document_id=document_id,
    )

    save_chat_message(
        db=db,
        session_id=session.id,
        role="user",
        content=message,
    )

    recent_history = get_recent_chat_history(
        db=db,
        session_id=session.id,
        limit=settings.chat_history_limit,
    )

    retrieved_chunks = retrieve_relevant_chunks(
    question=message,
    doc_id=document_id,
    top_k=settings.chat_context_chunks,
    use_keyword_search=True,
    use_reranker=False,
)

    chunks = expand_retrieved_chunks(
        retrieved_chunks,
        before=settings.rag_expand_before,
        after=settings.rag_expand_after,
    )

    sources = serialize_sources(chunks)
    
    print("RAG SOURCES:")
    for source in sources:
        print(source["page"], source["text"][:120])

    prompt = build_rag_prompt(
        current_message=message,
        recent_history=recent_history,
        chunks=chunks,
    )

    answer = ask_local_llm(prompt)

    save_chat_message(
        db=db,
        session_id=session.id,
        role="assistant",
        content=answer,
        sources=sources,
    )


    return {
        "session_id": session.id,
        "answer": answer,
        "sources": sources,
    }


def get_latest_session_for_document(
    db: Session,
    document_id: str,
) -> Optional[ChatSession]:
    return (
        db.query(ChatSession)
        .filter(ChatSession.document_id == document_id)
        .order_by(ChatSession.created_at.desc())
        .first()
    )


def get_messages_for_session(
    db: Session,
    session_id: str,
) -> List[Dict[str, Any]]:
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )

    result = []

    for message in messages:
        sources = []

        if message.sources_json:
            try:
                sources = json.loads(message.sources_json)
            except Exception:
                sources = []

        result.append(
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "sources": sources,
                "created_at": message.created_at.isoformat(),
            }
        )

    return result