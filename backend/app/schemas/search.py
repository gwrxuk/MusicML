"""Search-related Pydantic schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SearchFilters(BaseModel):
    """Schema for search filters."""

    duration_min: Optional[float] = None
    duration_max: Optional[float] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    tags: Optional[list[str]] = None
    has_speech: Optional[bool] = None
    has_music: Optional[bool] = None
    language: Optional[str] = None
    owner_id: Optional[UUID] = None
    is_public: Optional[bool] = None


class SearchRequest(BaseModel):
    """Schema for text search request."""

    query: str = Field(..., min_length=1, max_length=1000)
    filters: Optional[SearchFilters] = None
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)
    sort_by: str = Field(default="relevance", pattern="^(relevance|date|duration|views)$")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")


class SimilaritySearchRequest(BaseModel):
    """Schema for similarity search request."""

    video_id: UUID
    modality: str = Field(default="visual", pattern="^(visual|audio|text|combined)$")
    threshold: float = Field(default=0.7, ge=0, le=1)
    limit: int = Field(default=20, ge=1, le=100)


class MultimodalSearchRequest(BaseModel):
    """Schema for multimodal search request."""

    text_query: Optional[str] = Field(None, max_length=1000)
    image_data: Optional[str] = None  # Base64 encoded image
    audio_features: Optional[dict[str, Any]] = None
    weights: dict[str, float] = Field(
        default_factory=lambda: {"text": 0.4, "visual": 0.4, "audio": 0.2}
    )
    filters: Optional[SearchFilters] = None
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)


class SearchHighlight(BaseModel):
    """Schema for search result highlights."""

    field: str
    snippet: str
    timestamps: Optional[list[float]] = None


class SearchResult(BaseModel):
    """Schema for individual search result."""

    model_config = ConfigDict(from_attributes=True)

    video_id: UUID
    title: str
    description: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration: Optional[float] = None
    
    # Relevance
    score: float
    relevance_breakdown: dict[str, float] = Field(default_factory=dict)
    
    # Highlights
    highlights: list[SearchHighlight] = Field(default_factory=list)
    
    # Matched segments
    matched_segments: list[dict[str, Any]] = Field(default_factory=list)
    
    # Metadata
    tags: list[str] = Field(default_factory=list)
    created_at: datetime
    owner_username: Optional[str] = None


class SearchResponse(BaseModel):
    """Schema for search response."""

    query: str
    search_type: str
    total_results: int
    page: int
    limit: int
    total_pages: int
    results: list[SearchResult]
    
    # Search metadata
    response_time_ms: int
    filters_applied: dict[str, Any] = Field(default_factory=dict)
    
    # Suggestions
    spelling_suggestion: Optional[str] = None
    related_queries: list[str] = Field(default_factory=list)


class SearchSuggestion(BaseModel):
    """Schema for search suggestions/autocomplete."""

    text: str
    type: str  # "query", "tag", "title"
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchAutocompleteResponse(BaseModel):
    """Schema for autocomplete response."""

    query: str
    suggestions: list[SearchSuggestion]

