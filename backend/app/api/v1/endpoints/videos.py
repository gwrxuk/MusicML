"""Video management endpoints."""

import hashlib
import uuid
from datetime import datetime
from typing import Annotated

import aiofiles
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_active_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.models.video import ProcessingStatus, Video
from app.schemas.video import (
    VideoCreate,
    VideoDetailResponse,
    VideoProcessingStatus,
    VideoResponse,
    VideoUpdate,
    VideoUploadResponse,
)

router = APIRouter()


@router.post("/upload", response_model=VideoUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str, Form()],
    description: Annotated[str | None, Form()] = None,
    tags: Annotated[str | None, Form()] = None,
    is_public: Annotated[bool, Form()] = False,
    db: Annotated[AsyncSession, Depends(get_db)] = None,
    current_user: Annotated[User, Depends(get_current_active_user)] = None,
) -> dict:
    """Upload a new video for processing."""
    # Validate file type
    allowed_types = ["video/mp4", "video/webm", "video/quicktime", "video/x-msvideo"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type {file.content_type} not allowed. Allowed types: {allowed_types}",
        )
    
    # Check file size
    file_content = await file.read()
    file_size = len(file_content)
    max_size = settings.max_video_size_mb * 1024 * 1024
    
    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large. Maximum size: {settings.max_video_size_mb}MB",
        )
    
    # Calculate checksum
    checksum = hashlib.sha256(file_content).hexdigest()
    
    # Check for duplicate
    result = await db.execute(
        select(Video).where(Video.checksum == checksum, Video.owner_id == current_user.id)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video already exists",
        )
    
    # Generate unique file path
    video_id = uuid.uuid4()
    file_ext = file.filename.split(".")[-1] if "." in file.filename else "mp4"
    file_path = f"videos/{current_user.id}/{video_id}.{file_ext}"
    
    # Parse tags
    parsed_tags = []
    if tags:
        parsed_tags = [t.strip() for t in tags.split(",") if t.strip()]
    
    # Create video record
    video = Video(
        id=video_id,
        owner_id=current_user.id,
        title=title,
        description=description,
        tags=parsed_tags,
        original_filename=file.filename,
        file_path=file_path,
        file_size=file_size,
        mime_type=file.content_type,
        checksum=checksum,
        is_public=is_public,
        status=ProcessingStatus.UPLOADING.value,
    )
    
    db.add(video)
    await db.commit()
    
    # Upload to storage (in production, use S3/MinIO)
    # For now, save locally
    local_path = f"/tmp/videolens/{file_path}"
    import os
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    
    async with aiofiles.open(local_path, "wb") as f:
        await f.write(file_content)
    
    # Update status to pending
    video.status = ProcessingStatus.PENDING.value
    await db.commit()
    
    # Trigger async processing
    from app.workers.tasks import process_video_task
    process_video_task.delay(str(video_id))
    
    return {
        "video_id": video_id,
        "status": ProcessingStatus.PENDING.value,
        "message": "Video uploaded successfully. Processing will begin shortly.",
    }


@router.get("/", response_model=list[VideoResponse])
async def list_videos(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = 0,
    limit: int = 20,
    include_public: bool = True,
) -> list[Video]:
    """List videos for current user."""
    query = select(Video).where(Video.deleted_at.is_(None))
    
    if include_public:
        query = query.where(
            (Video.owner_id == current_user.id) | (Video.is_public == True)
        )
    else:
        query = query.where(Video.owner_id == current_user.id)
    
    query = query.order_by(Video.created_at.desc()).offset(skip).limit(limit)
    
    result = await db.execute(query)
    return list(result.scalars().all())


@router.get("/{video_id}", response_model=VideoDetailResponse)
async def get_video(
    video_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> Video:
    """Get video details."""
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.deleted_at.is_(None))
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    
    # Check access
    if not video.is_public and video.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    
    return video


@router.get("/{video_id}/status", response_model=VideoProcessingStatus)
async def get_video_status(
    video_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> dict:
    """Get video processing status."""
    result = await db.execute(
        select(Video).where(Video.id == video_id)
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    
    if video.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    
    # Determine completed stages based on status
    stages_completed = []
    status_order = [
        ProcessingStatus.UPLOADING,
        ProcessingStatus.PROCESSING,
        ProcessingStatus.EXTRACTING_FRAMES,
        ProcessingStatus.EXTRACTING_AUDIO,
        ProcessingStatus.TRANSCRIBING,
        ProcessingStatus.GENERATING_EMBEDDINGS,
        ProcessingStatus.INDEXING,
        ProcessingStatus.COMPLETED,
    ]
    
    current_index = next(
        (i for i, s in enumerate(status_order) if s.value == video.status),
        -1
    )
    
    if current_index > 0:
        stages_completed = [s.value for s in status_order[:current_index]]
    
    return {
        "video_id": video.id,
        "status": video.status,
        "progress": video.processing_progress,
        "error": video.processing_error,
        "stages_completed": stages_completed,
    }


@router.patch("/{video_id}", response_model=VideoResponse)
async def update_video(
    video_id: uuid.UUID,
    video_data: VideoUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> Video:
    """Update video metadata."""
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.deleted_at.is_(None))
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    
    if video.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    
    update_data = video_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(video, field, value)
    
    await db.commit()
    await db.refresh(video)
    
    return video


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(
    video_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> None:
    """Soft delete a video."""
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.deleted_at.is_(None))
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    
    if video.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    
    video.deleted_at = datetime.utcnow()
    await db.commit()
    
    # Trigger cleanup task
    from app.workers.tasks import cleanup_video_task
    cleanup_video_task.delay(str(video_id))


@router.post("/{video_id}/reprocess", response_model=VideoProcessingStatus)
async def reprocess_video(
    video_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> dict:
    """Reprocess a video."""
    result = await db.execute(
        select(Video).where(Video.id == video_id, Video.deleted_at.is_(None))
    )
    video = result.scalar_one_or_none()
    
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Video not found",
        )
    
    if video.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    
    # Reset status
    video.status = ProcessingStatus.PENDING.value
    video.processing_progress = 0.0
    video.processing_error = None
    await db.commit()
    
    # Trigger processing
    from app.workers.tasks import process_video_task
    process_video_task.delay(str(video_id))
    
    return {
        "video_id": video.id,
        "status": video.status,
        "progress": 0.0,
        "error": None,
        "stages_completed": [],
    }

