"""Elasticsearch service for text search and metadata indexing."""

import structlog
from elasticsearch import AsyncElasticsearch
from elasticsearch.helpers import async_bulk

from app.core.config import settings

logger = structlog.get_logger(__name__)


class ElasticsearchService:
    """Service for interacting with Elasticsearch."""

    def __init__(self):
        self.client = AsyncElasticsearch(hosts=[settings.elasticsearch_url])
        self.index_prefix = settings.elasticsearch_index_prefix
        self.video_index = f"{self.index_prefix}_videos"
        self.transcription_index = f"{self.index_prefix}_transcriptions"

    async def initialize(self) -> None:
        """Initialize Elasticsearch indices."""
        # Video index mapping
        video_mapping = {
            "mappings": {
                "properties": {
                    "video_id": {"type": "keyword"},
                    "owner_id": {"type": "keyword"},
                    "title": {
                        "type": "text",
                        "analyzer": "english",
                        "fields": {
                            "keyword": {"type": "keyword"},
                            "suggest": {
                                "type": "completion",
                                "analyzer": "simple",
                            },
                        },
                    },
                    "description": {
                        "type": "text",
                        "analyzer": "english",
                    },
                    "tags": {"type": "keyword"},
                    "detected_objects": {"type": "keyword"},
                    "detected_scenes": {"type": "keyword"},
                    "duration": {"type": "float"},
                    "created_at": {"type": "date"},
                    "is_public": {"type": "boolean"},
                    "language": {"type": "keyword"},
                    "has_speech": {"type": "boolean"},
                    "has_music": {"type": "boolean"},
                }
            },
            "settings": {
                "number_of_shards": 2,
                "number_of_replicas": 1,
                "analysis": {
                    "analyzer": {
                        "autocomplete": {
                            "tokenizer": "autocomplete",
                            "filter": ["lowercase"],
                        }
                    },
                    "tokenizer": {
                        "autocomplete": {
                            "type": "edge_ngram",
                            "min_gram": 2,
                            "max_gram": 20,
                            "token_chars": ["letter", "digit"],
                        }
                    },
                },
            },
        }

        # Transcription index mapping
        transcription_mapping = {
            "mappings": {
                "properties": {
                    "video_id": {"type": "keyword"},
                    "owner_id": {"type": "keyword"},
                    "full_text": {
                        "type": "text",
                        "analyzer": "english",
                    },
                    "segments": {
                        "type": "nested",
                        "properties": {
                            "text": {"type": "text", "analyzer": "english"},
                            "start_time": {"type": "float"},
                            "end_time": {"type": "float"},
                        },
                    },
                    "language": {"type": "keyword"},
                    "keywords": {"type": "keyword"},
                    "named_entities": {"type": "keyword"},
                    "is_public": {"type": "boolean"},
                }
            },
            "settings": {
                "number_of_shards": 2,
                "number_of_replicas": 1,
            },
        }

        # Create indices if they don't exist
        for index_name, mapping in [
            (self.video_index, video_mapping),
            (self.transcription_index, transcription_mapping),
        ]:
            if not await self.client.indices.exists(index=index_name):
                await self.client.indices.create(index=index_name, body=mapping)
                logger.info("Created Elasticsearch index", index=index_name)

        logger.info("Elasticsearch initialization complete")

    async def index_video(
        self,
        video_id: str,
        owner_id: str,
        title: str,
        description: str | None,
        tags: list[str],
        detected_objects: list[str],
        detected_scenes: list[str],
        duration: float | None,
        created_at: str,
        is_public: bool,
        language: str | None = None,
        has_speech: bool = False,
        has_music: bool = False,
    ) -> None:
        """Index a video document."""
        doc = {
            "video_id": video_id,
            "owner_id": owner_id,
            "title": title,
            "description": description,
            "tags": tags,
            "detected_objects": detected_objects,
            "detected_scenes": detected_scenes,
            "duration": duration,
            "created_at": created_at,
            "is_public": is_public,
            "language": language,
            "has_speech": has_speech,
            "has_music": has_music,
        }

        await self.client.index(
            index=self.video_index,
            id=video_id,
            document=doc,
        )
        logger.info("Indexed video", video_id=video_id)

    async def index_transcription(
        self,
        video_id: str,
        owner_id: str,
        full_text: str,
        segments: list[dict],
        language: str,
        keywords: list[str],
        named_entities: list[str],
        is_public: bool,
    ) -> None:
        """Index a transcription document."""
        doc = {
            "video_id": video_id,
            "owner_id": owner_id,
            "full_text": full_text,
            "segments": segments,
            "language": language,
            "keywords": keywords,
            "named_entities": named_entities,
            "is_public": is_public,
        }

        await self.client.index(
            index=self.transcription_index,
            id=f"{video_id}_transcription",
            document=doc,
        )
        logger.info("Indexed transcription", video_id=video_id)

    async def search_videos(
        self,
        query: str,
        filters: dict | None = None,
        page: int = 1,
        limit: int = 20,
        sort_by: str = "relevance",
    ) -> dict:
        """Search for videos."""
        # Build query
        must_clauses = [
            {
                "multi_match": {
                    "query": query,
                    "fields": [
                        "title^3",
                        "description^2",
                        "tags^2",
                        "detected_objects",
                        "detected_scenes",
                    ],
                    "type": "best_fields",
                    "fuzziness": "AUTO",
                }
            }
        ]

        filter_clauses = []

        # Access control filter
        if filters and "user_id" in filters:
            filter_clauses.append(
                {
                    "bool": {
                        "should": [
                            {"term": {"is_public": True}},
                            {"term": {"owner_id": filters["user_id"]}},
                        ],
                        "minimum_should_match": 1,
                    }
                }
            )

        # Apply additional filters
        if filters:
            if "duration_min" in filters:
                filter_clauses.append(
                    {"range": {"duration": {"gte": filters["duration_min"]}}}
                )
            if "duration_max" in filters:
                filter_clauses.append(
                    {"range": {"duration": {"lte": filters["duration_max"]}}}
                )
            if "has_speech" in filters:
                filter_clauses.append({"term": {"has_speech": filters["has_speech"]}})
            if "has_music" in filters:
                filter_clauses.append({"term": {"has_music": filters["has_music"]}})
            if "language" in filters:
                filter_clauses.append({"term": {"language": filters["language"]}})
            if "tags" in filters and filters["tags"]:
                filter_clauses.append({"terms": {"tags": filters["tags"]}})

        # Build sort
        sort = []
        if sort_by == "date":
            sort = [{"created_at": {"order": "desc"}}]
        elif sort_by == "duration":
            sort = [{"duration": {"order": "desc"}}]
        else:
            sort = [{"_score": {"order": "desc"}}]

        # Execute search
        body = {
            "query": {
                "bool": {
                    "must": must_clauses,
                    "filter": filter_clauses,
                }
            },
            "sort": sort,
            "from": (page - 1) * limit,
            "size": limit,
            "highlight": {
                "fields": {
                    "title": {},
                    "description": {},
                }
            },
        }

        response = await self.client.search(index=self.video_index, body=body)

        hits = response["hits"]["hits"]
        total = response["hits"]["total"]["value"]

        results = []
        for hit in hits:
            source = hit["_source"]
            highlights = hit.get("highlight", {})

            results.append(
                {
                    "video_id": source["video_id"],
                    "title": source["title"],
                    "description": source.get("description"),
                    "score": hit["_score"],
                    "highlights": [
                        {"field": field, "snippet": snippets[0]}
                        for field, snippets in highlights.items()
                    ],
                    "tags": source.get("tags", []),
                    "duration": source.get("duration"),
                    "created_at": source.get("created_at"),
                }
            )

        return {"total": total, "items": results}

    async def search_transcriptions(
        self,
        query: str,
        filters: dict | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """Search within transcriptions."""
        must_clauses = [
            {
                "multi_match": {
                    "query": query,
                    "fields": ["full_text", "keywords^2"],
                    "type": "best_fields",
                }
            }
        ]

        filter_clauses = []
        if filters and "user_id" in filters:
            filter_clauses.append(
                {
                    "bool": {
                        "should": [
                            {"term": {"is_public": True}},
                            {"term": {"owner_id": filters["user_id"]}},
                        ],
                        "minimum_should_match": 1,
                    }
                }
            )

        body = {
            "query": {
                "bool": {
                    "must": must_clauses,
                    "filter": filter_clauses,
                }
            },
            "from": (page - 1) * limit,
            "size": limit,
            "highlight": {
                "fields": {
                    "full_text": {"fragment_size": 150, "number_of_fragments": 3}
                }
            },
        }

        response = await self.client.search(index=self.transcription_index, body=body)

        hits = response["hits"]["hits"]
        total = response["hits"]["total"]["value"]

        results = []
        for hit in hits:
            source = hit["_source"]
            highlights = hit.get("highlight", {})

            results.append(
                {
                    "video_id": source["video_id"],
                    "score": hit["_score"],
                    "highlights": highlights.get("full_text", []),
                    "language": source.get("language"),
                    "keywords": source.get("keywords", []),
                }
            )

        return {"total": total, "items": results}

    async def autocomplete(
        self,
        query: str,
        limit: int = 10,
    ) -> list[dict]:
        """Get autocomplete suggestions."""
        body = {
            "suggest": {
                "title-suggest": {
                    "prefix": query,
                    "completion": {
                        "field": "title.suggest",
                        "size": limit,
                        "skip_duplicates": True,
                    },
                }
            }
        }

        response = await self.client.search(index=self.video_index, body=body)

        suggestions = []
        for option in response["suggest"]["title-suggest"][0]["options"]:
            suggestions.append(
                {
                    "text": option["text"],
                    "score": option["_score"],
                    "type": "title",
                }
            )

        return suggestions

    async def delete_video(self, video_id: str) -> None:
        """Delete video from indices."""
        await self.client.delete(index=self.video_index, id=video_id, ignore=[404])
        await self.client.delete(
            index=self.transcription_index,
            id=f"{video_id}_transcription",
            ignore=[404],
        )
        logger.info("Deleted video from indices", video_id=video_id)

    async def close(self) -> None:
        """Close the Elasticsearch client."""
        await self.client.close()

