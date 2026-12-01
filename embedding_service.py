from functools import lru_cache
from typing import Sequence
import numpy as np
from app.core.config import settings
from app.utils.text import normalize_text


class EmbeddingService:
    """Multilingual embeddings with an explicit TF-IDF character n-gram fallback.

    TF-IDF is useful for lexical similarity but is not cross-lingual semantic
    understanding. Set EMBEDDING_BACKEND=sentence-transformers to opt into the
    multilingual transformer model (requires a model download on first use).
    """
    def __init__(self) -> None:
        self.backend = settings.embedding_backend.lower()
        self._model = None

    def _load_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError("Install sentence-transformers to use this embedding backend") from exc
            self._model = SentenceTransformer(settings.embedding_model_name)
        return self._model

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        normalized = [normalize_text(t) for t in texts]
        if self.backend == "sentence-transformers":
            return np.asarray(self._load_model().encode(normalized, normalize_embeddings=True))
        # Deterministic vectorization for the demo. The vectorizer is fitted per
        # comparison batch so it needs no training corpus or external download.
        from sklearn.feature_extraction.text import TfidfVectorizer
        if not normalized:
            return np.empty((0, 0))
        vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 5), min_df=1,
                                     max_features=12000, sublinear_tf=True)
        try:
            # Keep the TF-IDF matrix sparse to avoid large dense allocations.
            return vectorizer.fit_transform(normalized)
        except ValueError:
            return np.zeros((len(normalized), 1), dtype=float)


@lru_cache

def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
