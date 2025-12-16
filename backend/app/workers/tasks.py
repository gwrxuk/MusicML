"""Celery tasks for video processing."""

import asyncio
import os
import tempfile
from datetime import datetime
from typing import Optional

import structlog
from celery import shared_task
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import async_session
from app.models.video import ProcessingStatus, Video, VideoFrame, VideoSegment
from app.models.audio import AudioTrack, Transcription
from app.ml.video.processor import VideoProcessor
from app.ml.audio.processor import AudioProcessor
from app.ml.text.processor import TextProcessor
from app.ml.embeddings.generator import EmbeddingGenerator
from app.services.storage import StorageService
from app.services.qdrant import QdrantService
from app.services.elasticsearch import ElasticsearchService
from app.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


def run_async(coro):
    """Run async function in Celery task."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=3)
def process_video_task(self, video_id: str):
    """Main video processing pipeline."""
    logger.info("Starting video processing", video_id=video_id)
    
    try:
        run_async(_process_video(video_id, self))
    except Exception as e:
        logger.error("Video processing failed", video_id=video_id, error=str(e))
        run_async(_update_video_status(video_id, ProcessingStatus.FAILED, str(e)))
        raise self.retry(exc=e, countdown=60)


async def _process_video(video_id: str, task):
    """Async video processing pipeline."""
    async with async_session() as db:
        # Get video
        result = await db.execute(select(Video).where(Video.id == video_id))
        video = result.scalar_one_or_none()
        
        if not video:
            raise ValueError(f"Video not found: {video_id}")
        
        # Initialize services
        video_processor = VideoProcessor()
        audio_processor = AudioProcessor()
        text_processor = TextProcessor()
        embedding_generator = EmbeddingGenerator()
        storage = StorageService()
        qdrant = QdrantService()
        elasticsearch = ElasticsearchService()
        
        try:
            # Stage 1: Processing - Extract metadata
            await _update_video_status(video_id, ProcessingStatus.PROCESSING, progress=5)
            
            video_path = f"/tmp/videolens/{video.file_path}"
            metadata = video_processor.get_video_metadata(video_path)
            
            video.duration = metadata["duration"]
            video.width = metadata["width"]
            video.height = metadata["height"]
            video.fps = metadata["fps"]
            video.codec = metadata["codec"]
            await db.commit()
            
            # Stage 2: Extract frames
            await _update_video_status(video_id, ProcessingStatus.EXTRACTING_FRAMES, progress=15)
            
            frames_data = []
            keyframes = video_processor.extract_keyframes(video_path, num_keyframes=20)
            
            for kf in keyframes:
                frame_bytes = video_processor.frame_to_bytes(kf["frame"])
                frame_url = await storage.upload_frame(
                    video_id,
                    frame_bytes,
                    kf["frame_number"],
                )
                
                frame = VideoFrame(
                    video_id=video.id,
                    frame_number=kf["frame_number"],
                    timestamp=kf["timestamp"],
                    frame_path=frame_url,
                    perceptual_hash=kf["perceptual_hash"],
                    is_keyframe=True,
                )
                db.add(frame)
                frames_data.append(kf["frame"])
            
            # Generate thumbnail
            thumbnail_data = video_processor.generate_thumbnail(video_path)
            video.thumbnail_url = await storage.upload_thumbnail(video_id, thumbnail_data)
            
            await db.commit()
            
            # Stage 3: Extract audio
            await _update_video_status(video_id, ProcessingStatus.EXTRACTING_AUDIO, progress=30)
            
            audio_path = audio_processor.extract_audio_from_video(video_path)
            audio_metadata = audio_processor.get_audio_metadata(audio_path)
            audio_features = audio_processor.extract_audio_features(audio_path)
            music_detection = audio_processor.detect_music(audio_path)
            
            audio_track = AudioTrack(
                video_id=video.id,
                file_path=audio_path,
                duration=audio_metadata["duration"],
                sample_rate=audio_metadata["sample_rate"],
                channels=audio_metadata["channels"],
                codec=audio_metadata.get("format"),
                has_speech=True,  # Will be updated by transcription
                has_music=music_detection["has_music"],
                audio_features=audio_features,
                tempo=audio_features.get("tempo"),
            )
            db.add(audio_track)
            await db.commit()
            
            # Stage 4: Transcribe
            await _update_video_status(video_id, ProcessingStatus.TRANSCRIBING, progress=45)
            
            transcription_result = audio_processor.transcribe(audio_path)
            
            # Process transcription text
            cleaned_text = text_processor.clean_transcription(transcription_result["text"])
            keywords = text_processor.extract_keywords(cleaned_text)
            entities = text_processor.extract_named_entities(cleaned_text)
            entity_texts = [e["text"] for e in entities]
            
            transcription = Transcription(
                video_id=video.id,
                audio_track_id=audio_track.id,
                full_text=cleaned_text,
                segments=transcription_result["segments"],
                language=transcription_result["language"],
                confidence=0.9,  # Whisper confidence
                model_used=f"whisper-{settings.whisper_model}",
                word_timestamps=transcription_result["word_timestamps"],
                keywords=keywords,
                named_entities=entity_texts,
            )
            db.add(transcription)
            
            audio_track.language = transcription_result["language"]
            audio_track.has_speech = len(cleaned_text) > 10
            
            await db.commit()
            
            # Stage 5: Generate embeddings
            await _update_video_status(video_id, ProcessingStatus.GENERATING_EMBEDDINGS, progress=60)
            
            # Load audio for embedding
            import librosa
            audio_array, sr = librosa.load(audio_path, sr=16000)
            
            # Generate video-level embeddings
            embeddings = await embedding_generator.generate_video_embeddings(
                frames=frames_data,
                audio=audio_array,
                transcription=cleaned_text,
                title=video.title,
                description=video.description,
            )
            
            # Store in Qdrant
            embedding_id = await qdrant.upsert_embeddings(
                video_id=video_id,
                owner_id=str(video.owner_id),
                embeddings=embeddings,
                metadata={
                    "title": video.title,
                    "duration": video.duration,
                    "is_public": video.is_public,
                    "has_speech": audio_track.has_speech,
                    "has_music": audio_track.has_music,
                    "language": transcription.language,
                },
            )
            
            video.embedding_ids = [embedding_id]
            
            # Stage 6: Index in Elasticsearch
            await _update_video_status(video_id, ProcessingStatus.INDEXING, progress=85)
            
            # Generate tags
            tags = text_processor.generate_tags(
                title=video.title,
                description=video.description,
                transcription=cleaned_text,
            )
            video.tags = list(set(video.tags + tags))
            
            # Index video
            await elasticsearch.index_video(
                video_id=video_id,
                owner_id=str(video.owner_id),
                title=video.title,
                description=video.description,
                tags=video.tags,
                detected_objects=[],
                detected_scenes=[],
                duration=video.duration,
                created_at=video.created_at.isoformat(),
                is_public=video.is_public,
                language=transcription.language,
                has_speech=audio_track.has_speech,
                has_music=audio_track.has_music,
            )
            
            # Index transcription
            await elasticsearch.index_transcription(
                video_id=video_id,
                owner_id=str(video.owner_id),
                full_text=cleaned_text,
                segments=transcription_result["segments"],
                language=transcription.language,
                keywords=keywords,
                named_entities=entity_texts,
                is_public=video.is_public,
            )
            
            # Complete
            video.status = ProcessingStatus.COMPLETED.value
            video.processing_progress = 100
            video.processed_at = datetime.utcnow()
            
            await db.commit()
            
            logger.info("Video processing completed", video_id=video_id)
            
        except Exception as e:
            logger.error("Processing error", video_id=video_id, error=str(e))
            video.status = ProcessingStatus.FAILED.value
            video.processing_error = str(e)
            await db.commit()
            raise


async def _update_video_status(
    video_id: str,
    status: ProcessingStatus,
    error: Optional[str] = None,
    progress: float = 0,
):
    """Update video processing status."""
    async with async_session() as db:
        result = await db.execute(select(Video).where(Video.id == video_id))
        video = result.scalar_one_or_none()
        
        if video:
            video.status = status.value
            video.processing_progress = progress
            if error:
                video.processing_error = error
            await db.commit()


@celery_app.task
def cleanup_video_task(video_id: str):
    """Clean up deleted video files."""
    logger.info("Cleaning up video", video_id=video_id)
    run_async(_cleanup_video(video_id))


async def _cleanup_video(video_id: str):
    """Async cleanup of video files and indices."""
    async with async_session() as db:
        result = await db.execute(select(Video).where(Video.id == video_id))
        video = result.scalar_one_or_none()
        
        if not video:
            return
        
        # Delete from storage
        storage = StorageService()
        await storage.delete_video_files(str(video.owner_id), video_id)
        
        # Delete from vector DB
        qdrant = QdrantService()
        await qdrant.delete_video_embeddings(video_id)
        
        # Delete from Elasticsearch
        elasticsearch = ElasticsearchService()
        await elasticsearch.delete_video(video_id)
        
        logger.info("Video cleanup completed", video_id=video_id)


@celery_app.task
def cleanup_orphaned_files():
    """Periodic task to clean up orphaned files."""
    logger.info("Starting orphaned files cleanup")
    # Implementation would check storage for files not linked to any video


@celery_app.task
def update_search_indices():
    """Periodic task to update search indices."""
    logger.info("Starting search index update")
    # Implementation would sync any out-of-date indices

