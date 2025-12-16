"""Search endpoints."""

import time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.models.video import Video
from app.schemas.search import (
    MultimodalSearchRequest,
    SearchAutocompleteResponse,
    SearchRequest,
    SearchResponse,
    SearchResult,
    SearchSuggestion,
    SimilaritySearchRequest,
)
from app.services.search import SearchService

router = APIRouter()


@router.get("/", response_model=SearchResponse)
async def text_search(
    q: Annotated[str, Query(min_length=1, max_length=1000)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="relevance", pattern="^(relevance|date|duration)$"),
    duration_min: float | None = None,
    duration_max: float | None = None,
    has_speech: bool | None = None,
    has_music: bool | None = None,
    language: str | None = None,
    tags: str | None = None,
) -> dict:
    """Search videos using text query."""
    start_time = time.time()
    
    search_service = SearchService()
    
    # Build filters
    filters = {}
    if duration_min is not None:
        filters["duration_min"] = duration_min
    if duration_max is not None:
        filters["duration_max"] = duration_max
    if has_speech is not None:
        filters["has_speech"] = has_speech
    if has_music is not None:
        filters["has_music"] = has_music
    if language:
        filters["language"] = language
    if tags:
        filters["tags"] = [t.strip() for t in tags.split(",")]
    
    # Add user filter for private videos
    filters["user_id"] = str(current_user.id)
    
    # Perform search
    results = await search_service.text_search(
        query=q,
        filters=filters,
        page=page,
        limit=limit,
        sort_by=sort_by,
    )
    
    response_time = int((time.time() - start_time) * 1000)
    
    # Log search to history
    await search_service.log_search(
        user_id=current_user.id,
        query=q,
        search_type="text",
        filters=filters,
        total_results=results["total"],
        response_time_ms=response_time,
        db=db,
    )
    
    return {
        "query": q,
        "search_type": "text",
        "total_results": results["total"],
        "page": page,
        "limit": limit,
        "total_pages": (results["total"] + limit - 1) // limit,
        "results": results["items"],
        "response_time_ms": response_time,
        "filters_applied": filters,
        "spelling_suggestion": results.get("spelling_suggestion"),
        "related_queries": results.get("related_queries", []),
    }


@router.post("/multimodal", response_model=SearchResponse)
async def multimodal_search(
    request: MultimodalSearchRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> dict:
    """Search videos using multimodal query (text, image, audio)."""
    start_time = time.time()
    
    if not request.text_query and not request.image_data and not request.audio_features:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one query modality must be provided",
        )
    
    search_service = SearchService()
    
    # Build filters
    filters = {}
    if request.filters:
        filters = request.filters.model_dump(exclude_none=True)
    filters["user_id"] = str(current_user.id)
    
    # Perform multimodal search
    results = await search_service.multimodal_search(
        text_query=request.text_query,
        image_data=request.image_data,
        audio_features=request.audio_features,
        weights=request.weights,
        filters=filters,
        page=request.page,
        limit=request.limit,
    )
    
    response_time = int((time.time() - start_time) * 1000)
    
    # Log search
    await search_service.log_search(
        user_id=current_user.id,
        query=request.text_query or "[multimodal]",
        search_type="multimodal",
        filters=filters,
        total_results=results["total"],
        response_time_ms=response_time,
        db=db,
    )
    
    return {
        "query": request.text_query or "[multimodal search]",
        "search_type": "multimodal",
        "total_results": results["total"],
        "page": request.page,
        "limit": request.limit,
        "total_pages": (results["total"] + request.limit - 1) // request.limit,
        "results": results["items"],
        "response_time_ms": response_time,
        "filters_applied": filters,
        "spelling_suggestion": None,
        "related_queries": [],
    }


@router.get("/similar/{video_id}", response_model=SearchResponse)
async def similarity_search(
    video_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    modality: str = Query(default="combined", pattern="^(visual|audio|text|combined)$"),
    threshold: float = Query(default=0.7, ge=0, le=1),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    """Find videos similar to a given video."""
    start_time = time.time()
    
    # Check if video exists and user has access
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.deleted_at.is_(None))
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    
    if not video.is_public and video.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    
    search_service = SearchService()
    
    # Perform similarity search
    results = await search_service.similarity_search(
        video_id=str(video_id),
        modality=modality,
        threshold=threshold,
        limit=limit,
        user_id=str(current_user.id),
    )
    
    response_time = int((time.time() - start_time) * 1000)
    
    return {
        "query": f"similar:{video_id}",
        "search_type": "similar",
        "total_results": len(results["items"]),
        "page": 1,
        "limit": limit,
        "total_pages": 1,
        "results": results["items"],
        "response_time_ms": response_time,
        "filters_applied": {"modality": modality, "threshold": threshold},
        "spelling_suggestion": None,
        "related_queries": [],
    }


@router.get("/autocomplete", response_model=SearchAutocompleteResponse)
async def autocomplete(
    q: Annotated[str, Query(min_length=1, max_length=100)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    limit: int = Query(default=10, ge=1, le=50),
) -> dict:
    """Get search autocomplete suggestions."""
    search_service = SearchService()
    
    suggestions = await search_service.autocomplete(
        query=q,
        user_id=str(current_user.id),
        limit=limit,
    )
    
    return {
        "query": q,
        "suggestions": suggestions,
    }


@router.get("/trending", response_model=list[str])
async def trending_searches(
    current_user: Annotated[User, Depends(get_current_active_user)],
    limit: int = Query(default=10, ge=1, le=50),
) -> list[str]:
    """Get trending search queries."""
    search_service = SearchService()
    return await search_service.get_trending_searches(limit=limit)


@router.get("/history")
async def search_history(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict]:
    """Get user's search history."""
    from app.models.search import SearchHistory
    
    result = await db.execute(
        select(SearchHistory)
        .where(SearchHistory.user_id == current_user.id)
        .order_by(SearchHistory.created_at.desc())
        .limit(limit)
    )
    
    history = result.scalars().all()
    
    return [
        {
            "id": str(h.id),
            "query": h.query_text,
            "search_type": h.search_type,
            "total_results": h.total_results,
            "created_at": h.created_at.isoformat(),
        }
        for h in history
    ]

