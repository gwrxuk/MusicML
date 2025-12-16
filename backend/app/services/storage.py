"""Object storage service for video and media files."""

import io
import structlog
from minio import Minio
from minio.error import S3Error

from app.core.config import settings

logger = structlog.get_logger(__name__)


class StorageService:
    """Service for managing object storage (S3/MinIO)."""

    def __init__(self):
        # Parse endpoint
        endpoint = settings.s3_endpoint.replace("http://", "").replace("https://", "")
        secure = settings.s3_endpoint.startswith("https://")

        self.client = Minio(
            endpoint,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            secure=secure,
        )

        self.video_bucket = settings.s3_bucket_videos
        self.thumbnail_bucket = settings.s3_bucket_thumbnails
        self.processed_bucket = settings.s3_bucket_processed

    async def initialize(self) -> None:
        """Initialize storage buckets."""
        buckets = [
            self.video_bucket,
            self.thumbnail_bucket,
            self.processed_bucket,
        ]

        for bucket in buckets:
            if not self.client.bucket_exists(bucket):
                self.client.make_bucket(bucket)
                logger.info("Created bucket", bucket=bucket)

        logger.info("Storage initialization complete")

    async def upload_file(
        self,
        bucket: str,
        object_name: str,
        file_data: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload a file to storage."""
        try:
            data_stream = io.BytesIO(file_data)
            self.client.put_object(
                bucket,
                object_name,
                data_stream,
                length=len(file_data),
                content_type=content_type,
            )

            logger.info(
                "File uploaded",
                bucket=bucket,
                object_name=object_name,
                size=len(file_data),
            )

            return f"{settings.s3_endpoint}/{bucket}/{object_name}"

        except S3Error as e:
            logger.error(
                "Failed to upload file",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    async def upload_video(
        self,
        user_id: str,
        video_id: str,
        file_data: bytes,
        content_type: str,
        extension: str = "mp4",
    ) -> str:
        """Upload a video file."""
        object_name = f"{user_id}/{video_id}.{extension}"
        return await self.upload_file(
            self.video_bucket,
            object_name,
            file_data,
            content_type,
        )

    async def upload_thumbnail(
        self,
        video_id: str,
        thumbnail_data: bytes,
        index: int = 0,
    ) -> str:
        """Upload a video thumbnail."""
        object_name = f"{video_id}/thumb_{index}.jpg"
        return await self.upload_file(
            self.thumbnail_bucket,
            object_name,
            thumbnail_data,
            "image/jpeg",
        )

    async def upload_frame(
        self,
        video_id: str,
        frame_data: bytes,
        frame_number: int,
    ) -> str:
        """Upload an extracted video frame."""
        object_name = f"{video_id}/frames/frame_{frame_number:06d}.jpg"
        return await self.upload_file(
            self.processed_bucket,
            object_name,
            frame_data,
            "image/jpeg",
        )

    async def upload_audio(
        self,
        video_id: str,
        audio_data: bytes,
        format: str = "wav",
    ) -> str:
        """Upload extracted audio."""
        object_name = f"{video_id}/audio.{format}"
        content_type = "audio/wav" if format == "wav" else f"audio/{format}"
        return await self.upload_file(
            self.processed_bucket,
            object_name,
            audio_data,
            content_type,
        )

    async def get_file(self, bucket: str, object_name: str) -> bytes:
        """Download a file from storage."""
        try:
            response = self.client.get_object(bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data

        except S3Error as e:
            logger.error(
                "Failed to get file",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    async def get_presigned_url(
        self,
        bucket: str,
        object_name: str,
        expires_in: int = 3600,
    ) -> str:
        """Get a presigned URL for downloading a file."""
        from datetime import timedelta

        url = self.client.presigned_get_object(
            bucket,
            object_name,
            expires=timedelta(seconds=expires_in),
        )
        return url

    async def get_upload_presigned_url(
        self,
        bucket: str,
        object_name: str,
        expires_in: int = 3600,
    ) -> str:
        """Get a presigned URL for uploading a file."""
        from datetime import timedelta

        url = self.client.presigned_put_object(
            bucket,
            object_name,
            expires=timedelta(seconds=expires_in),
        )
        return url

    async def delete_file(self, bucket: str, object_name: str) -> None:
        """Delete a file from storage."""
        try:
            self.client.remove_object(bucket, object_name)
            logger.info("File deleted", bucket=bucket, object_name=object_name)

        except S3Error as e:
            logger.error(
                "Failed to delete file",
                bucket=bucket,
                object_name=object_name,
                error=str(e),
            )
            raise

    async def delete_video_files(self, user_id: str, video_id: str) -> None:
        """Delete all files associated with a video."""
        # Delete original video
        try:
            objects = self.client.list_objects(
                self.video_bucket,
                prefix=f"{user_id}/{video_id}",
            )
            for obj in objects:
                self.client.remove_object(self.video_bucket, obj.object_name)
        except S3Error:
            pass

        # Delete thumbnails
        try:
            objects = self.client.list_objects(
                self.thumbnail_bucket,
                prefix=f"{video_id}/",
            )
            for obj in objects:
                self.client.remove_object(self.thumbnail_bucket, obj.object_name)
        except S3Error:
            pass

        # Delete processed files
        try:
            objects = self.client.list_objects(
                self.processed_bucket,
                prefix=f"{video_id}/",
            )
            for obj in objects:
                self.client.remove_object(self.processed_bucket, obj.object_name)
        except S3Error:
            pass

        logger.info("Deleted all video files", video_id=video_id)

    async def list_objects(
        self,
        bucket: str,
        prefix: str = "",
    ) -> list[dict]:
        """List objects in a bucket."""
        objects = self.client.list_objects(bucket, prefix=prefix, recursive=True)
        return [
            {
                "name": obj.object_name,
                "size": obj.size,
                "last_modified": obj.last_modified,
            }
            for obj in objects
        ]

