from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    database_url: str = "sqlite:///./pdfnoter.db"
    # repo_root/pdfs (backend folder is repo_root/backend)
    pdf_dir: str = str((Path(__file__).resolve().parents[3] / "pdfs").resolve())

    vector_db_dir: str = str((Path(__file__).resolve().parents[3] / "vector_db").resolve())

    # embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_model: str = "BAAI/bge-base-en-v1.5"
    embedding_batch_size: int = 32

    rag_chunk_size: int = 350 
    rag_chunk_overlap: int = 75

    reranker_model: str = "BAAI/bge-reranker-base"
    reranker_enabled: bool = True
    reranker_candidate_k: int = 30
    reranker_final_k: int = 5

    rrf_k: int = 60

    ollama_base_url: str = "http://localhost:11434"
    chat_model: str = "qwen2.5:7b"
    chat_history_limit: int = 20
    chat_context_chunks: int = 5
    rag_expand_before: int = 5
    rag_expand_after: int = 5


settings = Settings()

