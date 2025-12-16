"""Search service combining vector and text search."""

import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.services.qdrant import QdrantService
from app.services.elasticsearch import ElasticsearchService
from app.models.search import SearchHistory

logger = structlog.get_logger(__name__)


class SearchService:
    """Unified search service combining vector and text search."""

    def __init__(self):
        self.qdrant = QdrantService()
        self.elasticsearch = ElasticsearchService()

    async def text_search(
        self,
        query: str,
        filters: dict | None = None,
        page: int = 1,
        limit: int = 20,
        sort_by: str = "relevance",
    ) -> dict:
        """Perform text-based search using Elasticsearch."""
        # Search in video metadata
        video_results = await self.elasticsearch.search_videos(
            query=query,
            filters=filters,
            page=page,
            limit=limit,
            sort_by=sort_by,
        )

        # Search in transcriptions
        transcription_results = await self.elasticsearch.search_transcriptions(
            query=query,
            filters=filters,
            page=page,
            limit=limit,
        )

        # Merge and deduplicate results
        video_ids = {r["video_id"] for r in video_results["items"]}
        merged_results = video_results["items"].copy()

        # Add transcription matches that aren't already in video results
        for tr in transcription_results["items"]:
            if tr["video_id"] not in video_ids:
                merged_results.append(
                    {
                        "video_id": tr["video_id"],
                        "title": "",  # Will be filled from DB
                        "score": tr["score"] * 0.8,  # Slightly lower score for transcript-only matches
                        "highlights": [
                            {"field": "transcript", "snippet": h}
                            for h in tr.get("highlights", [])
                        ],
                        "matched_in_transcript": True,
                    }
                )
                video_ids.add(tr["video_id"])

        # Sort by score
        merged_results.sort(key=lambda x: x.get("score", 0), reverse=True)

        # Apply limit
        merged_results = merged_results[:limit]

        return {
            "total": video_results["total"] + transcription_results["total"],
            "items": merged_results,
            "spelling_suggestion": None,  # Could add spell check
            "related_queries": [],  # Could add query expansion
        }

    async def multimodal_search(
        self,
        text_query: str | None = None,
        image_data: str | None = None,
        audio_features: dict | None = None,
        weights: dict[str, float] | None = None,
        filters: dict | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """Perform multimodal search combining text, visual, and audio."""
        if weights is None:
            weights = {"text": 0.4, "visual": 0.4, "audio": 0.2}

        all_results = {}
        scores = {}

        # Text search
        if text_query:
            # Generate text embedding
            from app.ml.embeddings.text import TextEmbeddingService
            text_service = TextEmbeddingService()
            text_embedding = await text_service.generate_embedding(text_query)

            text_results = await self.qdrant.search_similar(
                query_vector=text_embedding,
                vector_name="text",
                limit=limit * 2,  # Get more for fusion
                filters=filters,
            )

            for result in text_results:
                video_id = result["video_id"]
                if video_id not in all_results:
                    all_results[video_id] = result
                    scores[video_id] = {}
                scores[video_id]["text"] = result["score"]

        # Visual search (from image)
        if image_data:
            from app.ml.embeddings.visual import VisualEmbeddingService
            visual_service = VisualEmbeddingService()
            visual_embedding = await visual_service.generate_embedding_from_base64(
                image_data
            )

            visual_results = await self.qdrant.search_similar(
                query_vector=visual_embedding,
                vector_name="visual",
                limit=limit * 2,
                filters=filters,
            )

            for result in visual_results:
                video_id = result["video_id"]
                if video_id not in all_results:
                    all_results[video_id] = result
                    scores[video_id] = {}
                scores[video_id]["visual"] = result["score"]

        # Audio search
        if audio_features:
            from app.ml.embeddings.audio import AudioEmbeddingService
            audio_service = AudioEmbeddingService()
            audio_embedding = await audio_service.generate_embedding_from_features(
                audio_features
            )

            audio_results = await self.qdrant.search_similar(
                query_vector=audio_embedding,
                vector_name="audio",
                limit=limit * 2,
                filters=filters,
            )

            for result in audio_results:
                video_id = result["video_id"]
                if video_id not in all_results:
                    all_results[video_id] = result
                    scores[video_id] = {}
                scores[video_id]["audio"] = result["score"]

        # Fuse scores using weighted average
        fused_results = []
        for video_id, result in all_results.items():
            video_scores = scores[video_id]
            fused_score = 0
            total_weight = 0

            for modality, weight in weights.items():
                if modality in video_scores:
                    fused_score += video_scores[modality] * weight
                    total_weight += weight

            if total_weight > 0:
                fused_score /= total_weight

            fused_results.append(
                {
                    "video_id": video_id,
                    "score": fused_score,
                    "relevance_breakdown": video_scores,
                    "metadata": result.get("metadata", {}),
                }
            )

        # Sort by fused score
        fused_results.sort(key=lambda x: x["score"], reverse=True)

        # Apply pagination
        start = (page - 1) * limit
        end = start + limit
        paginated_results = fused_results[start:end]

        return {
            "total": len(fused_results),
            "items": paginated_results,
        }

    async def similarity_search(
        self,
        video_id: str,
        modality: str = "combined",
        threshold: float = 0.7,
        limit: int = 20,
        user_id: str | None = None,
    ) -> dict:
        """Find videos similar to a given video."""
        # Get embeddings for the source video
        video_embeddings = await self.qdrant.get_video_embeddings(video_id)

        if not video_embeddings:
            return {"total": 0, "items": []}

        # Use the first embedding (full video)
        source_embedding = video_embeddings[0]
        vectors = source_embedding.get("vectors", {})

        if modality not in vectors:
            # Fall back to combined if requested modality not available
            modality = "combined" if "combined" in vectors else list(vectors.keys())[0]

        query_vector = vectors[modality]

        # Search for similar
        filters = {"user_id": user_id} if user_id else None
        results = await self.qdrant.search_similar(
            query_vector=query_vector,
            vector_name=modality,
            limit=limit + 1,  # +1 to exclude the source video
            score_threshold=threshold,
            filters=filters,
        )

        # Filter out the source video
        filtered_results = [r for r in results if r["video_id"] != video_id][:limit]

        return {
            "total": len(filtered_results),
            "items": filtered_results,
        }

    async def autocomplete(
        self,
        query: str,
        user_id: str | None = None,
        limit: int = 10,
    ) -> list[dict]:
        """Get autocomplete suggestions."""
        suggestions = await self.elasticsearch.autocomplete(query=query, limit=limit)

        return [
            {
                "text": s["text"],
                "type": s.get("type", "query"),
                "score": s.get("score", 0),
                "metadata": {},
            }
            for s in suggestions
        ]

    async def get_trending_searches(self, limit: int = 10) -> list[str]:
        """Get trending search queries."""
        # In production, this would aggregate from search history
        # For now, return placeholder trending topics
        return [
            "nature documentary",
            "cooking tutorial",
            "music video",
            "sports highlights",
            "travel vlog",
            "tech review",
            "movie trailer",
            "gaming stream",
            "educational content",
            "comedy sketch",
        ][:limit]

    async def log_search(
        self,
        user_id: UUID,
        query: str,
        search_type: str,
        filters: dict,
        total_results: int,
        response_time_ms: int,
        db: AsyncSession,
    ) -> None:
        """Log search to history."""
        search_log = SearchHistory(
            user_id=user_id,
            query_text=query,
            search_type=search_type,
            filters=filters,
            total_results=total_results,
            response_time_ms=response_time_ms,
        )

        db.add(search_log)
        await db.commit()

        logger.info(
            "Search logged",
            user_id=str(user_id),
            query=query,
            search_type=search_type,
            total_results=total_results,
            response_time_ms=response_time_ms,
        )

