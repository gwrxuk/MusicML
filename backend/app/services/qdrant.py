"""Qdrant vector database service."""

import structlog
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from qdrant_client.http.models import Distance, VectorParams

from app.core.config import settings

logger = structlog.get_logger(__name__)


class QdrantService:
    """Service for interacting with Qdrant vector database."""

    def __init__(self):
        self.client = QdrantClient(url=settings.qdrant_url)
        self.collection_name = settings.qdrant_collection_name
        self.vector_size = settings.qdrant_vector_size

    async def initialize(self) -> None:
        """Initialize Qdrant collections."""
        collections = self.client.get_collections().collections
        collection_names = [c.name for c in collections]

        # Create main video embeddings collection
        if self.collection_name not in collection_names:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config={
                    "visual": VectorParams(
                        size=512,  # CLIP embedding size
                        distance=Distance.COSINE,
                    ),
                    "audio": VectorParams(
                        size=768,  # Audio embedding size
                        distance=Distance.COSINE,
                    ),
                    "text": VectorParams(
                        size=768,  # Text embedding size
                        distance=Distance.COSINE,
                    ),
                    "combined": VectorParams(
                        size=768,  # Fused embedding size
                        distance=Distance.COSINE,
                    ),
                },
            )
            logger.info(
                "Created Qdrant collection",
                collection=self.collection_name,
            )

        # Create payload indices for filtering
        self.client.create_payload_index(
            collection_name=self.collection_name,
            field_name="video_id",
            field_schema=rest.PayloadSchemaType.KEYWORD,
        )
        self.client.create_payload_index(
            collection_name=self.collection_name,
            field_name="owner_id",
            field_schema=rest.PayloadSchemaType.KEYWORD,
        )
        self.client.create_payload_index(
            collection_name=self.collection_name,
            field_name="is_public",
            field_schema=rest.PayloadSchemaType.BOOL,
        )
        self.client.create_payload_index(
            collection_name=self.collection_name,
            field_name="segment_type",
            field_schema=rest.PayloadSchemaType.KEYWORD,
        )

        logger.info("Qdrant initialization complete")

    async def upsert_embeddings(
        self,
        video_id: str,
        owner_id: str,
        embeddings: dict[str, list[float]],
        metadata: dict,
        segment_id: str | None = None,
        segment_type: str = "full",
    ) -> str:
        """Upsert video embeddings into Qdrant."""
        import uuid

        point_id = str(uuid.uuid4())
        
        payload = {
            "video_id": video_id,
            "owner_id": owner_id,
            "segment_id": segment_id,
            "segment_type": segment_type,
            "is_public": metadata.get("is_public", False),
            **metadata,
        }

        vectors = {}
        if "visual" in embeddings:
            vectors["visual"] = embeddings["visual"]
        if "audio" in embeddings:
            vectors["audio"] = embeddings["audio"]
        if "text" in embeddings:
            vectors["text"] = embeddings["text"]
        if "combined" in embeddings:
            vectors["combined"] = embeddings["combined"]

        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                rest.PointStruct(
                    id=point_id,
                    vector=vectors,
                    payload=payload,
                )
            ],
        )

        logger.info(
            "Upserted embeddings",
            video_id=video_id,
            point_id=point_id,
            vector_types=list(vectors.keys()),
        )

        return point_id

    async def search_similar(
        self,
        query_vector: list[float],
        vector_name: str,
        limit: int = 20,
        score_threshold: float = 0.7,
        filters: dict | None = None,
    ) -> list[dict]:
        """Search for similar vectors."""
        filter_conditions = []

        if filters:
            if "user_id" in filters:
                filter_conditions.append(
                    rest.FieldCondition(
                        key="owner_id",
                        match=rest.MatchValue(value=filters["user_id"]),
                    )
                )
            if "is_public" in filters:
                filter_conditions.append(
                    rest.FieldCondition(
                        key="is_public",
                        match=rest.MatchValue(value=filters["is_public"]),
                    )
                )

        # Include public videos or user's own videos
        access_filter = rest.Filter(
            should=[
                rest.FieldCondition(
                    key="is_public",
                    match=rest.MatchValue(value=True),
                ),
            ]
        )
        if filters and "user_id" in filters:
            access_filter.should.append(
                rest.FieldCondition(
                    key="owner_id",
                    match=rest.MatchValue(value=filters["user_id"]),
                )
            )

        search_filter = rest.Filter(must=[access_filter])
        if filter_conditions:
            search_filter.must.extend(filter_conditions)

        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=(vector_name, query_vector),
            limit=limit,
            score_threshold=score_threshold,
            with_payload=True,
            query_filter=search_filter,
        )

        return [
            {
                "id": str(result.id),
                "score": result.score,
                "video_id": result.payload.get("video_id"),
                "segment_id": result.payload.get("segment_id"),
                "metadata": result.payload,
            }
            for result in results
        ]

    async def delete_video_embeddings(self, video_id: str) -> None:
        """Delete all embeddings for a video."""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=rest.FilterSelector(
                filter=rest.Filter(
                    must=[
                        rest.FieldCondition(
                            key="video_id",
                            match=rest.MatchValue(value=video_id),
                        )
                    ]
                )
            ),
        )
        logger.info("Deleted embeddings for video", video_id=video_id)

    async def get_video_embeddings(self, video_id: str) -> list[dict]:
        """Get all embeddings for a video."""
        results = self.client.scroll(
            collection_name=self.collection_name,
            scroll_filter=rest.Filter(
                must=[
                    rest.FieldCondition(
                        key="video_id",
                        match=rest.MatchValue(value=video_id),
                    )
                ]
            ),
            with_vectors=True,
            with_payload=True,
        )

        return [
            {
                "id": str(point.id),
                "vectors": point.vector,
                "metadata": point.payload,
            }
            for point in results[0]
        ]

