"""Combined embedding generator for multimodal content."""

import numpy as np
import structlog

from app.ml.embeddings.visual import VisualEmbeddingService
from app.ml.embeddings.audio import AudioEmbeddingService
from app.ml.embeddings.text import TextEmbeddingService

logger = structlog.get_logger(__name__)


class EmbeddingGenerator:
    """Generate and fuse embeddings from multiple modalities."""

    def __init__(self):
        self.visual_service = VisualEmbeddingService()
        self.audio_service = AudioEmbeddingService()
        self.text_service = TextEmbeddingService()
        self.output_dim = 768

    async def generate_video_embeddings(
        self,
        frames: list[np.ndarray] | None = None,
        audio: np.ndarray | None = None,
        transcription: str | None = None,
        title: str | None = None,
        description: str | None = None,
        sample_rate: int = 16000,
    ) -> dict[str, list[float]]:
        """
        Generate embeddings for a video from all available modalities.
        
        Returns:
            Dictionary with embeddings for each modality and a fused embedding.
        """
        embeddings = {}

        # Visual embeddings (average of frame embeddings)
        if frames and len(frames) > 0:
            from PIL import Image
            images = [Image.fromarray(f) for f in frames]
            frame_embeddings = await self.visual_service.generate_batch_embeddings(images)

            # Average pooling
            visual_embedding = np.mean(frame_embeddings, axis=0)
            visual_embedding = visual_embedding / np.linalg.norm(visual_embedding)
            embeddings["visual"] = visual_embedding.tolist()

            logger.info("Generated visual embedding", num_frames=len(frames))

        # Audio embedding
        if audio is not None and len(audio) > 0:
            audio_embedding = await self.audio_service.generate_embedding(
                audio, sample_rate=sample_rate
            )
            embeddings["audio"] = audio_embedding

            logger.info("Generated audio embedding")

        # Text embedding (from transcription and metadata)
        text_parts = []
        if title:
            text_parts.append(f"Title: {title}")
        if description:
            text_parts.append(f"Description: {description}")
        if transcription:
            # Take first 1000 chars of transcription
            text_parts.append(f"Content: {transcription[:1000]}")

        if text_parts:
            combined_text = " ".join(text_parts)
            text_embedding = await self.text_service.generate_embedding(combined_text)
            embeddings["text"] = text_embedding

            logger.info("Generated text embedding")

        # Generate fused embedding
        if embeddings:
            embeddings["combined"] = await self._fuse_embeddings(embeddings)

        return embeddings

    async def generate_segment_embeddings(
        self,
        frame: np.ndarray | None = None,
        audio_segment: np.ndarray | None = None,
        transcript_segment: str | None = None,
        sample_rate: int = 16000,
    ) -> dict[str, list[float]]:
        """Generate embeddings for a video segment."""
        embeddings = {}

        # Visual embedding
        if frame is not None:
            visual_embedding = await self.visual_service.generate_embedding_from_array(frame)
            embeddings["visual"] = visual_embedding

        # Audio embedding
        if audio_segment is not None and len(audio_segment) > 0:
            audio_embedding = await self.audio_service.generate_embedding(
                audio_segment, sample_rate=sample_rate
            )
            embeddings["audio"] = audio_embedding

        # Text embedding
        if transcript_segment:
            text_embedding = await self.text_service.generate_embedding(transcript_segment)
            embeddings["text"] = text_embedding

        # Fused embedding
        if embeddings:
            embeddings["combined"] = await self._fuse_embeddings(embeddings)

        return embeddings

    async def _fuse_embeddings(
        self,
        embeddings: dict[str, list[float]],
        weights: dict[str, float] | None = None,
    ) -> list[float]:
        """
        Fuse embeddings from multiple modalities using weighted average.
        
        Args:
            embeddings: Dictionary of modality -> embedding
            weights: Optional weights for each modality
        """
        if weights is None:
            weights = {"visual": 0.4, "audio": 0.2, "text": 0.4}

        # Ensure all embeddings have the same dimension
        target_dim = self.output_dim
        normalized_embeddings = []
        total_weight = 0

        for modality, embedding in embeddings.items():
            if modality == "combined":
                continue

            weight = weights.get(modality, 0.33)
            emb_array = np.array(embedding)

            # Resize if needed
            if len(emb_array) != target_dim:
                if len(emb_array) < target_dim:
                    # Pad with zeros
                    emb_array = np.pad(emb_array, (0, target_dim - len(emb_array)))
                else:
                    # Truncate
                    emb_array = emb_array[:target_dim]

            normalized_embeddings.append(emb_array * weight)
            total_weight += weight

        if not normalized_embeddings:
            return [0.0] * target_dim

        # Weighted average
        fused = np.sum(normalized_embeddings, axis=0) / total_weight

        # Normalize
        fused = fused / (np.linalg.norm(fused) + 1e-8)

        return fused.tolist()

    async def generate_query_embedding(
        self,
        text_query: str | None = None,
        image_query: np.ndarray | None = None,
        audio_query: np.ndarray | None = None,
        weights: dict[str, float] | None = None,
    ) -> dict[str, list[float]]:
        """Generate embeddings for a search query."""
        embeddings = {}

        if text_query:
            text_embedding = await self.text_service.generate_embedding(text_query)
            embeddings["text"] = text_embedding

            # Also generate CLIP text embedding for visual matching
            clip_text_embedding = await self.visual_service.generate_text_embedding(
                text_query
            )
            embeddings["visual"] = clip_text_embedding

        if image_query is not None:
            visual_embedding = await self.visual_service.generate_embedding_from_array(
                image_query
            )
            embeddings["visual"] = visual_embedding

        if audio_query is not None:
            audio_embedding = await self.audio_service.generate_embedding(audio_query)
            embeddings["audio"] = audio_embedding

        if embeddings:
            embeddings["combined"] = await self._fuse_embeddings(embeddings, weights)

        return embeddings

