from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.rag.chat_service import answer_chat_message
from app.models.chat import ChatSession

from typing import Optional
from pydantic import BaseModel

from app.rag.chat_service import (
    answer_chat_message,
    get_latest_session_for_document,
    get_messages_for_session,
)

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    document_id: Optional[str] = None
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list = []


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    sources: list = []
    created_at: str


class ChatSessionResponse(BaseModel):
    session_id: Optional[str] = None
    document_id: Optional[str] = None
    messages: list[ChatMessageResponse] = []

@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)):
    try:
        return answer_chat_message(
            db=db,
            message=request.message,
            document_id=request.document_id,
            session_id=request.session_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    
@router.get("/chat/document/{document_id}", response_model=ChatSessionResponse)
def get_document_chat(document_id: str, db: Session = Depends(get_db)):
    if not document_id:
        raise ValueError("document_id is required for PDF chat")
    session = get_latest_session_for_document(
        db=db,
        document_id=document_id,
    )

    if not session:
        return {
            "session_id": None,
            "document_id": document_id,
            "messages": [],
        }

    messages = get_messages_for_session(
        db=db,
        session_id=session.id,
    )

    return {
        "session_id": session.id,
        "document_id": session.document_id,
        "messages": messages,
    }


@router.get("/chat/session/{session_id}", response_model=ChatSessionResponse)
def get_chat_session(session_id: str, db: Session = Depends(get_db)):
    session = db.get(ChatSession, session_id)

    if not session:
        return {
            "session_id": None,
            "document_id": None,
            "messages": [],
        }

    messages = get_messages_for_session(
        db=db,
        session_id=session.id,
    )

    return {
        "session_id": session.id,
        "document_id": session.document_id,
        "messages": messages,
    }