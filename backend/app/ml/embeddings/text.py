"""Text embedding generation."""

import numpy as np
import structlog
import torch

from app.core.config import settings

logger = structlog.get_logger(__name__)


class TextEmbeddingService:
    """Generate text embeddings for semantic search."""

    def __init__(self):
        self._model = None
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self.embedding_dim = 768

    @property
    def model(self):
        """Lazy load text embedding model."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(settings.embedding_model)
            self._model.to(self._device)
            logger.info(
                "Loaded text embedding model",
                model=settings.embedding_model,
                device=self._device,
            )
        return self._model

    async def generate_embedding(
        self,
        text: str,
    ) -> list[float]:
        """Generate embedding for a single text."""
        embedding = self.model.encode(
            text,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return embedding.tolist()

    async def generate_batch_embeddings(
        self,
        texts: list[str],
        batch_size: int = 32,
    ) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        embeddings = self.model.encode(
            texts,
            normalize_embeddings=True,
            batch_size=batch_size,
            show_progress_bar=False,
        )

        logger.info("Generated batch text embeddings", count=len(texts))
        return [emb.tolist() for emb in embeddings]

    async def compute_similarity(
        self,
        text1: str,
        text2: str,
    ) -> float:
        """Compute semantic similarity between two texts."""
        from sentence_transformers import util

        emb1 = self.model.encode(text1, normalize_embeddings=True)
        emb2 = self.model.encode(text2, normalize_embeddings=True)

        similarity = util.cos_sim(emb1, emb2)
        return float(similarity[0][0])

    async def semantic_search(
        self,
        query: str,
        corpus: list[str],
        top_k: int = 10,
    ) -> list[dict]:
        """Perform semantic search over a corpus."""
        from sentence_transformers import util

        query_embedding = self.model.encode(query, normalize_embeddings=True)
        corpus_embeddings = self.model.encode(corpus, normalize_embeddings=True)

        scores = util.cos_sim(query_embedding, corpus_embeddings)[0]

        # Get top-k results
        top_results = torch.topk(scores, k=min(top_k, len(corpus)))

        results = []
        for score, idx in zip(top_results.values, top_results.indices):
            results.append(
                {
                    "index": int(idx),
                    "text": corpus[idx],
                    "score": float(score),
                }
            )

        return results

