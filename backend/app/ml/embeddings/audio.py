"""Audio embedding generation."""

import numpy as np
import structlog
import torch

from app.core.config import settings

logger = structlog.get_logger(__name__)


class AudioEmbeddingService:
    """Generate audio embeddings for similarity search."""

    def __init__(self):
        self._model = None
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self.embedding_dim = 768

    @property
    def model(self):
        """Lazy load audio embedding model."""
        if self._model is None:
            from transformers import Wav2Vec2Model, Wav2Vec2Processor

            model_name = "facebook/wav2vec2-base-960h"
            self._model = {
                "model": Wav2Vec2Model.from_pretrained(model_name),
                "processor": Wav2Vec2Processor.from_pretrained(model_name),
            }
            self._model["model"].to(self._device)
            self._model["model"].eval()
            logger.info("Loaded audio embedding model", model=model_name, device=self._device)
        return self._model

    async def generate_embedding(
        self,
        audio: np.ndarray,
        sample_rate: int = 16000,
    ) -> list[float]:
        """Generate embedding for audio array."""
        model = self.model["model"]
        processor = self.model["processor"]

        # Process audio
        inputs = processor(
            audio,
            sampling_rate=sample_rate,
            return_tensors="pt",
            padding=True,
        )
        inputs = {k: v.to(self._device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = model(**inputs)
            # Use mean pooling over time dimension
            embedding = outputs.last_hidden_state.mean(dim=1)[0].cpu().numpy()

        # Normalize
        embedding = embedding / np.linalg.norm(embedding)

        return embedding.tolist()

    async def generate_embedding_from_file(
        self,
        audio_path: str,
    ) -> list[float]:
        """Generate embedding from audio file."""
        import librosa

        # Load audio at 16kHz (required by wav2vec2)
        audio, sr = librosa.load(audio_path, sr=16000)

        return await self.generate_embedding(audio, sample_rate=sr)

    async def generate_embedding_from_features(
        self,
        features: dict,
    ) -> list[float]:
        """Generate embedding from pre-computed audio features."""
        # Create a feature vector from the audio features
        feature_vector = []

        # MFCCs
        if "mfcc_mean" in features:
            feature_vector.extend(features["mfcc_mean"])
        if "mfcc_std" in features:
            feature_vector.extend(features["mfcc_std"])

        # Spectral features
        if "spectral_centroid_mean" in features:
            feature_vector.append(features["spectral_centroid_mean"] / 10000)  # Normalize
        if "spectral_rolloff_mean" in features:
            feature_vector.append(features["spectral_rolloff_mean"] / 10000)

        # Other features
        if "zero_crossing_rate_mean" in features:
            feature_vector.append(features["zero_crossing_rate_mean"])
        if "tempo" in features:
            feature_vector.append(features["tempo"] / 200)  # Normalize
        if "rms_mean" in features:
            feature_vector.append(features["rms_mean"])

        # Chroma features
        if "chroma_mean" in features:
            feature_vector.extend(features["chroma_mean"])

        # Pad or truncate to embedding_dim
        feature_vector = np.array(feature_vector)
        if len(feature_vector) < self.embedding_dim:
            feature_vector = np.pad(
                feature_vector,
                (0, self.embedding_dim - len(feature_vector)),
            )
        else:
            feature_vector = feature_vector[:self.embedding_dim]

        # Normalize
        feature_vector = feature_vector / (np.linalg.norm(feature_vector) + 1e-8)

        return feature_vector.tolist()

    async def generate_batch_embeddings(
        self,
        audio_segments: list[np.ndarray],
        sample_rate: int = 16000,
    ) -> list[list[float]]:
        """Generate embeddings for multiple audio segments."""
        embeddings = []
        for audio in audio_segments:
            emb = await self.generate_embedding(audio, sample_rate)
            embeddings.append(emb)

        logger.info("Generated batch audio embeddings", count=len(embeddings))
        return embeddings

