"""Video-related Pydantic schemas."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class VideoBase(BaseModel):
    """Base video schema."""

    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    is_public: bool = False


class VideoCreate(VideoBase):
    """Schema for video creation."""

    pass


class VideoUpdate(BaseModel):
    """Schema for video updates."""

    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    is_public: Optional[bool] = None


class VideoProcessingStatus(BaseModel):
    """Schema for video processing status."""

    model_config = ConfigDict(from_attributes=True)

    video_id: UUID
    status: str
    progress: float = Field(ge=0, le=100)
    error: Optional[str] = None
    stages_completed: list[str] = Field(default_factory=list)


class VideoMetadata(BaseModel):
    """Schema for video metadata."""

    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    codec: Optional[str] = None
    bitrate: Optional[int] = None
    file_size: int
    mime_type: str


class VideoResponse(VideoBase):
    """Schema for video responses."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    original_filename: str
    file_size: int
    mime_type: str
    
    # Video properties
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    
    # URLs
    thumbnail_url: Optional[str] = None
    preview_gif_url: Optional[str] = None
    
    # Processing
    status: str
    processing_progress: float
    
    # ML metadata
    detected_objects: list[str] = Field(default_factory=list)
    detected_scenes: list[str] = Field(default_factory=list)
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    processed_at: Optional[datetime] = None


class VideoUploadResponse(BaseModel):
    """Schema for video upload response."""

    video_id: UUID
    upload_url: Optional[str] = None  # For presigned URL uploads
    status: str
    message: str


class VideoSegmentResponse(BaseModel):
    """Schema for video segment response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    video_id: UUID
    segment_index: int
    start_time: float
    end_time: float
    scene_description: Optional[str] = None
    detected_activities: list[str] = Field(default_factory=list)
    sentiment: Optional[str] = None


class VideoFrameResponse(BaseModel):
    """Schema for video frame response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    video_id: UUID
    frame_number: int
    timestamp: float
    frame_url: str
    detected_objects: list[str] = Field(default_factory=list)
    detected_text: Optional[str] = None
    is_keyframe: bool


class TranscriptionResponse(BaseModel):
    """Schema for transcription response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    video_id: UUID
    full_text: str
    language: str
    confidence: float
    segments: list[dict] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    named_entities: list[str] = Field(default_factory=list)


class VideoDetailResponse(VideoResponse):
    """Detailed video response with all related data."""

    segments: list[VideoSegmentResponse] = Field(default_factory=list)
    keyframes: list[VideoFrameResponse] = Field(default_factory=list)
    transcription: Optional[TranscriptionResponse] = None
    ml_metadata: dict[str, Any] = Field(default_factory=dict)

