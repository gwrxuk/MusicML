"""Visual embedding generation using CLIP."""

import base64
import io
from typing import Optional

import numpy as np
import structlog
import torch
from PIL import Image

from app.core.config import settings

logger = structlog.get_logger(__name__)


class VisualEmbeddingService:
    """Generate visual embeddings using CLIP model."""

    def __init__(self):
        self._model = None
        self._processor = None
        self._device = "cuda" if torch.cuda.is_available() else "cpu"

    @property
    def model(self):
        """Lazy load CLIP model."""
        if self._model is None:
            from transformers import CLIPModel
            self._model = CLIPModel.from_pretrained(settings.clip_model)
            self._model.to(self._device)
            self._model.eval()
            logger.info("Loaded CLIP model", model=settings.clip_model, device=self._device)
        return self._model

    @property
    def processor(self):
        """Lazy load CLIP processor."""
        if self._processor is None:
            from transformers import CLIPProcessor
            self._processor = CLIPProcessor.from_pretrained(settings.clip_model)
        return self._processor

    async def generate_embedding(
        self,
        image: Image.Image,
    ) -> list[float]:
        """Generate embedding for a single image."""
        inputs = self.processor(images=image, return_tensors="pt")
        inputs = {k: v.to(self._device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self.model.get_image_features(**inputs)
            embedding = outputs[0].cpu().numpy()

        # Normalize
        embedding = embedding / np.linalg.norm(embedding)

        return embedding.tolist()

    async def generate_embedding_from_array(
        self,
        frame: np.ndarray,
    ) -> list[float]:
        """Generate embedding from numpy array (RGB frame)."""
        image = Image.fromarray(frame)
        return await self.generate_embedding(image)

    async def generate_embedding_from_base64(
        self,
        image_data: str,
    ) -> list[float]:
        """Generate embedding from base64 encoded image."""
        # Remove data URL prefix if present
        if "," in image_data:
            image_data = image_data.split(",")[1]

        image_bytes = base64.b64decode(image_data)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        return await self.generate_embedding(image)

    async def generate_batch_embeddings(
        self,
        images: list[Image.Image],
        batch_size: int = 16,
    ) -> list[list[float]]:
        """Generate embeddings for a batch of images."""
        all_embeddings = []

        for i in range(0, len(images), batch_size):
            batch = images[i:i + batch_size]
            inputs = self.processor(images=batch, return_tensors="pt", padding=True)
            inputs = {k: v.to(self._device) for k, v in inputs.items()}

            with torch.no_grad():
                outputs = self.model.get_image_features(**inputs)
                embeddings = outputs.cpu().numpy()

            # Normalize each embedding
            for emb in embeddings:
                emb = emb / np.linalg.norm(emb)
                all_embeddings.append(emb.tolist())

        logger.info(
            "Generated batch embeddings",
            num_images=len(images),
            num_batches=(len(images) + batch_size - 1) // batch_size,
        )

        return all_embeddings

    async def generate_text_embedding(
        self,
        text: str,
    ) -> list[float]:
        """Generate CLIP text embedding for text-to-image search."""
        inputs = self.processor(text=[text], return_tensors="pt", padding=True)
        inputs = {k: v.to(self._device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self.model.get_text_features(**inputs)
            embedding = outputs[0].cpu().numpy()

        # Normalize
        embedding = embedding / np.linalg.norm(embedding)

        return embedding.tolist()

    async def compute_similarity(
        self,
        image_embedding: list[float],
        text_embedding: list[float],
    ) -> float:
        """Compute cosine similarity between image and text embeddings."""
        img_emb = np.array(image_embedding)
        txt_emb = np.array(text_embedding)

        similarity = np.dot(img_emb, txt_emb) / (
            np.linalg.norm(img_emb) * np.linalg.norm(txt_emb)
        )

        return float(similarity)

