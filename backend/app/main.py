from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.rag.pdf_ingest import ingest_all_pdfs

from app.db.session import Base, engine
from app.models.document import Document
from app.models.chat import ChatSession, ChatMessage
from app.rag.pdf_ingest import ingest_all_pdfs

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)


        result = ingest_all_pdfs(force=False)
        logger.info("RAG startup indexing result: %s", result)
    except Exception:
        logger.exception("RAG startup indexing failed")

    yield


app = FastAPI(title="pdf-noter backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")