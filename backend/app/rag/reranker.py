from functools import lru_cache
from typing import Any, Dict, List

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.core.config import settings


@lru_cache(maxsize=1)
def get_reranker():
    tokenizer = AutoTokenizer.from_pretrained(settings.reranker_model)
    model = AutoModelForSequenceClassification.from_pretrained(settings.reranker_model)

    model.eval()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)

    return tokenizer, model, device


def rerank_chunks(
    question: str,
    chunks: List[Dict[str, Any]],
    final_k: int = 5,
) -> List[Dict[str, Any]]:
    if not chunks:
        return []

    tokenizer, model, device = get_reranker()

    pairs = [
        [question, chunk["text"]]
        for chunk in chunks
    ]

    inputs = tokenizer(
        pairs,
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="pt",
    )

    inputs = {
        key: value.to(device)
        for key, value in inputs.items()
    }

    with torch.no_grad():
        outputs = model(**inputs)
        scores = outputs.logits.view(-1).float().cpu().tolist()

    reranked = []

    for chunk, rerank_score in zip(chunks, scores):
        new_chunk = dict(chunk)
        new_chunk["rerank_score"] = float(rerank_score)
        reranked.append(new_chunk)

    reranked.sort(
        key=lambda item: item["rerank_score"],
        reverse=True,
    )

    return reranked[:final_k]