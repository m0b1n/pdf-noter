import json
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.chat import ChatMessage, ChatSession
from app.rag.llm import ask_local_llm

import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.chat import ChatMessage, ChatSession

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
        return "No previous conversation."

    lines = []

    for message in messages:
        role = "User" if message.role == "user" else "Assistant"
        lines.append(f"{role}: {message.content}")

    return "\n".join(lines)


def build_prompt(
    current_message: str,
    recent_history: List[ChatMessage],
) -> str:
    history_text = format_chat_history(recent_history)

    return f"""
You are a helpful PDF assistant.

Use the recent conversation to understand context and follow-up questions.
For now, answer normally. Later, PDF retrieval context will be added.

Recent conversation:
{history_text}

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
    session = get_or_create_chat_session(
        db=db,
        session_id=session_id,
        document_id=document_id,
    )

    # Save current user message first
    save_chat_message(
        db=db,
        session_id=session.id,
        role="user",
        content=message,
    )

    # Load recent history after saving user message,
    # so the current message appears in the conversation context.
    recent_history = get_recent_chat_history(
        db=db,
        session_id=session.id,
        limit=settings.chat_history_limit,
    )

    prompt = build_prompt(
        current_message=message,
        recent_history=recent_history,
    )

    answer = ask_local_llm(prompt)

    sources: List[Dict[str, Any]] = []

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

        result.append({
            "id": message.id,
            "role": message.role,
            "content": message.content,
            "sources": sources,
            "created_at": message.created_at.isoformat(),
        })

    return result