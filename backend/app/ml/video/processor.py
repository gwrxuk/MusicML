"""Video processing pipeline."""

import io
import os
import tempfile
from pathlib import Path
from typing import Generator

import cv2
import numpy as np
import structlog
from PIL import Image

from app.core.config import settings

logger = structlog.get_logger(__name__)


class VideoProcessor:
    """Process video files for ML analysis."""

    def __init__(self):
        self.fps_target = settings.frames_per_second
        self.thumbnail_width = settings.thumbnail_width
        self.thumbnail_height = settings.thumbnail_height

    def get_video_metadata(self, video_path: str) -> dict:
        """Extract metadata from a video file."""
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"Cannot open video file: {video_path}")

        metadata = {
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": cap.get(cv2.CAP_PROP_FPS),
            "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            "duration": cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS),
            "codec": self._get_fourcc_string(int(cap.get(cv2.CAP_PROP_FOURCC))),
        }

        cap.release()

        logger.info("Extracted video metadata", path=video_path, metadata=metadata)
        return metadata

    def _get_fourcc_string(self, fourcc: int) -> str:
        """Convert fourcc int to string."""
        return "".join([chr((fourcc >> 8 * i) & 0xFF) for i in range(4)])

    def extract_frames(
        self,
        video_path: str,
        fps: float | None = None,
        max_frames: int | None = None,
    ) -> Generator[tuple[int, float, np.ndarray], None, None]:
        """
        Extract frames from a video.
        
        Yields:
            Tuple of (frame_number, timestamp, frame_array)
        """
        if fps is None:
            fps = self.fps_target

        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"Cannot open video file: {video_path}")

        video_fps = cap.get(cv2.CAP_PROP_FPS)
        frame_interval = max(1, int(video_fps / fps))
        frame_count = 0
        extracted_count = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_count % frame_interval == 0:
                timestamp = frame_count / video_fps
                # Convert BGR to RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                yield frame_count, timestamp, frame_rgb
                extracted_count += 1

                if max_frames and extracted_count >= max_frames:
                    break

            frame_count += 1

        cap.release()
        logger.info(
            "Extracted frames",
            video_path=video_path,
            total_frames=frame_count,
            extracted_frames=extracted_count,
        )

    def generate_thumbnail(
        self,
        video_path: str,
        timestamp: float | None = None,
    ) -> bytes:
        """Generate a thumbnail from a video."""
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"Cannot open video file: {video_path}")

        # If timestamp not specified, use 10% into the video
        if timestamp is None:
            total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            fps = cap.get(cv2.CAP_PROP_FPS)
            timestamp = (total_frames * 0.1) / fps

        # Seek to timestamp
        cap.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000)
        ret, frame = cap.read()
        cap.release()

        if not ret:
            raise ValueError("Failed to extract thumbnail frame")

        # Convert to RGB and resize
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(frame_rgb)
        img.thumbnail((self.thumbnail_width, self.thumbnail_height), Image.Resampling.LANCZOS)

        # Convert to JPEG bytes
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        return buffer.getvalue()

    def generate_preview_gif(
        self,
        video_path: str,
        duration: float = 3.0,
        fps: int = 10,
        width: int = 320,
    ) -> bytes:
        """Generate an animated GIF preview of the video."""
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"Cannot open video file: {video_path}")

        video_fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        video_duration = total_frames / video_fps

        # Calculate frame sampling
        gif_frames = int(duration * fps)
        frame_interval = int(video_fps / fps)

        # Start from 10% into the video
        start_frame = int(total_frames * 0.1)
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

        frames = []
        for _ in range(gif_frames):
            ret, frame = cap.read()
            if not ret:
                break

            # Convert and resize
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame_rgb)

            # Calculate height to maintain aspect ratio
            aspect_ratio = img.height / img.width
            height = int(width * aspect_ratio)
            img = img.resize((width, height), Image.Resampling.LANCZOS)

            frames.append(img)

            # Skip frames
            for _ in range(frame_interval - 1):
                cap.read()

        cap.release()

        if not frames:
            raise ValueError("Failed to extract frames for GIF")

        # Create GIF
        buffer = io.BytesIO()
        frames[0].save(
            buffer,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=int(1000 / fps),
            loop=0,
        )
        return buffer.getvalue()

    def detect_scene_changes(
        self,
        video_path: str,
        threshold: float = 30.0,
    ) -> list[dict]:
        """Detect scene changes in a video."""
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"Cannot open video file: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        scenes = []
        prev_frame = None
        frame_count = 0
        scene_start = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Convert to grayscale for comparison
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            if prev_frame is not None:
                # Calculate frame difference
                diff = cv2.absdiff(prev_frame, gray)
                mean_diff = np.mean(diff)

                if mean_diff > threshold:
                    # Scene change detected
                    scenes.append(
                        {
                            "start_frame": scene_start,
                            "end_frame": frame_count - 1,
                            "start_time": scene_start / fps,
                            "end_time": (frame_count - 1) / fps,
                        }
                    )
                    scene_start = frame_count

            prev_frame = gray
            frame_count += 1

        # Add final scene
        scenes.append(
            {
                "start_frame": scene_start,
                "end_frame": frame_count - 1,
                "start_time": scene_start / fps,
                "end_time": (frame_count - 1) / fps,
            }
        )

        cap.release()

        logger.info(
            "Detected scene changes",
            video_path=video_path,
            num_scenes=len(scenes),
        )
        return scenes

    def extract_keyframes(
        self,
        video_path: str,
        num_keyframes: int = 10,
    ) -> list[dict]:
        """Extract representative keyframes from a video."""
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"Cannot open video file: {video_path}")

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)

        # Calculate intervals
        interval = total_frames // (num_keyframes + 1)

        keyframes = []
        for i in range(1, num_keyframes + 1):
            frame_num = i * interval
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_num)

            ret, frame = cap.read()
            if not ret:
                continue

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Calculate perceptual hash
            import imagehash
            img = Image.fromarray(frame_rgb)
            phash = str(imagehash.phash(img))

            keyframes.append(
                {
                    "frame_number": frame_num,
                    "timestamp": frame_num / fps,
                    "frame": frame_rgb,
                    "perceptual_hash": phash,
                }
            )

        cap.release()

        logger.info(
            "Extracted keyframes",
            video_path=video_path,
            num_keyframes=len(keyframes),
        )
        return keyframes

    def segment_video(
        self,
        video_path: str,
        segment_duration: float | None = None,
    ) -> list[dict]:
        """Segment video into chunks for processing."""
        if segment_duration is None:
            segment_duration = settings.video_chunk_duration_seconds

        metadata = self.get_video_metadata(video_path)
        total_duration = metadata["duration"]

        segments = []
        start_time = 0.0
        segment_index = 0

        while start_time < total_duration:
            end_time = min(start_time + segment_duration, total_duration)
            segments.append(
                {
                    "segment_index": segment_index,
                    "start_time": start_time,
                    "end_time": end_time,
                    "duration": end_time - start_time,
                }
            )
            start_time = end_time
            segment_index += 1

        logger.info(
            "Segmented video",
            video_path=video_path,
            num_segments=len(segments),
            segment_duration=segment_duration,
        )
        return segments

    def frame_to_bytes(self, frame: np.ndarray, format: str = "JPEG") -> bytes:
        """Convert a frame array to bytes."""
        img = Image.fromarray(frame)
        buffer = io.BytesIO()
        img.save(buffer, format=format, quality=90)
        return buffer.getvalue()

