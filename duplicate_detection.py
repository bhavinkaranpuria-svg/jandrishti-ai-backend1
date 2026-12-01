from sklearn.metrics.pairwise import cosine_similarity
from app.core.config import settings
from app.ml.embedding_service import get_embedding_service


def find_similar_texts(query: str, candidates: list[tuple[int, str]], limit: int = 10,
                       threshold: float | None = None) -> list[dict]:
    if not query or not candidates:
        return []
    texts = [query] + [text for _, text in candidates]
    vectors = get_embedding_service().encode(texts)
    sims = cosine_similarity(vectors[:1], vectors[1:]).flatten()
    minimum = threshold if threshold is not None else settings.similarity_threshold
    results = [
        {"grievance_id": candidates[i][0], "similarity_score": round(float(score), 4)}
        for i, score in enumerate(sims) if float(score) >= minimum
    ]
    return sorted(results, key=lambda x: x["similarity_score"], reverse=True)[:limit]
