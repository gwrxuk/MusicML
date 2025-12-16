"""Audio processing pipeline."""

import io
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import librosa
import numpy as np
import soundfile as sf
import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)


class AudioProcessor:
    """Process audio from video files for ML analysis."""

    def __init__(self):
        self.sample_rate = 16000  # Standard for speech processing
        self.whisper_model = settings.whisper_model

    def extract_audio_from_video(
        self,
        video_path: str,
        output_path: Optional[str] = None,
        format: str = "wav",
    ) -> str:
        """Extract audio track from a video file using FFmpeg."""
        if output_path is None:
            output_path = tempfile.mktemp(suffix=f".{format}")

        cmd = [
            "ffmpeg",
            "-i", video_path,
            "-vn",  # No video
            "-acodec", "pcm_s16le" if format == "wav" else "libmp3lame",
            "-ar", str(self.sample_rate),
            "-ac", "1",  # Mono
            "-y",  # Overwrite output
            output_path,
        ]

        try:
            subprocess.run(cmd, check=True, capture_output=True)
            logger.info(
                "Extracted audio",
                video_path=video_path,
                output_path=output_path,
            )
            return output_path
        except subprocess.CalledProcessError as e:
            logger.error(
                "Failed to extract audio",
                video_path=video_path,
                error=e.stderr.decode(),
            )
            raise

    def get_audio_metadata(self, audio_path: str) -> dict:
        """Get metadata from an audio file."""
        y, sr = librosa.load(audio_path, sr=None)
        duration = librosa.get_duration(y=y, sr=sr)

        info = sf.info(audio_path)

        return {
            "duration": duration,
            "sample_rate": info.samplerate,
            "channels": info.channels,
            "format": info.format,
            "subtype": info.subtype,
        }

    def extract_audio_features(self, audio_path: str) -> dict:
        """Extract audio features for ML analysis."""
        # Load audio
        y, sr = librosa.load(audio_path, sr=self.sample_rate)

        # Extract features
        features = {}

        # MFCCs (Mel-frequency cepstral coefficients)
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
        features["mfcc_mean"] = np.mean(mfccs, axis=1).tolist()
        features["mfcc_std"] = np.std(mfccs, axis=1).tolist()

        # Spectral features
        spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
        features["spectral_centroid_mean"] = float(np.mean(spectral_centroids))
        features["spectral_centroid_std"] = float(np.std(spectral_centroids))

        spectral_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
        features["spectral_rolloff_mean"] = float(np.mean(spectral_rolloff))

        # Zero crossing rate
        zcr = librosa.feature.zero_crossing_rate(y)[0]
        features["zero_crossing_rate_mean"] = float(np.mean(zcr))

        # Chroma features
        chroma = librosa.feature.chroma_stft(y=y, sr=sr)
        features["chroma_mean"] = np.mean(chroma, axis=1).tolist()

        # Tempo
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        features["tempo"] = float(tempo)

        # RMS energy
        rms = librosa.feature.rms(y=y)[0]
        features["rms_mean"] = float(np.mean(rms))
        features["rms_std"] = float(np.std(rms))

        logger.info("Extracted audio features", audio_path=audio_path)
        return features

    def detect_speech_segments(
        self,
        audio_path: str,
        min_speech_duration: float = 0.5,
    ) -> list[dict]:
        """Detect speech segments in audio using VAD (Voice Activity Detection)."""
        y, sr = librosa.load(audio_path, sr=self.sample_rate)

        # Use librosa's onset detection as a simple VAD
        # In production, use webrtcvad or silero-vad
        intervals = librosa.effects.split(y, top_db=20)

        speech_segments = []
        for start_sample, end_sample in intervals:
            start_time = start_sample / sr
            end_time = end_sample / sr
            duration = end_time - start_time

            if duration >= min_speech_duration:
                speech_segments.append(
                    {
                        "start_time": start_time,
                        "end_time": end_time,
                        "duration": duration,
                    }
                )

        logger.info(
            "Detected speech segments",
            audio_path=audio_path,
            num_segments=len(speech_segments),
        )
        return speech_segments

    def detect_music(self, audio_path: str) -> dict:
        """Detect if audio contains music."""
        y, sr = librosa.load(audio_path, sr=self.sample_rate)

        # Use harmonic-percussive separation
        y_harmonic, y_percussive = librosa.effects.hpss(y)

        # Calculate ratio of harmonic to percussive content
        harmonic_energy = np.sum(y_harmonic ** 2)
        percussive_energy = np.sum(y_percussive ** 2)
        total_energy = harmonic_energy + percussive_energy

        if total_energy == 0:
            return {"has_music": False, "confidence": 0.0}

        harmonic_ratio = harmonic_energy / total_energy

        # Music typically has higher harmonic content
        # Also check for consistent tempo
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        beat_strength = len(beat_frames) / (librosa.get_duration(y=y, sr=sr) or 1)

        # Combine signals
        music_score = (harmonic_ratio * 0.6) + (min(beat_strength / 2, 0.4))
        has_music = music_score > 0.4

        result = {
            "has_music": has_music,
            "confidence": float(music_score),
            "harmonic_ratio": float(harmonic_ratio),
            "tempo": float(tempo),
            "beat_strength": float(beat_strength),
        }

        logger.info("Detected music", audio_path=audio_path, result=result)
        return result

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
    ) -> dict:
        """Transcribe audio using Whisper."""
        import whisper

        model = whisper.load_model(self.whisper_model)

        # Transcribe with word timestamps
        result = model.transcribe(
            audio_path,
            language=language,
            word_timestamps=True,
            verbose=False,
        )

        # Extract segments
        segments = []
        for segment in result["segments"]:
            segments.append(
                {
                    "id": segment["id"],
                    "start": segment["start"],
                    "end": segment["end"],
                    "text": segment["text"].strip(),
                }
            )

        # Extract word-level timestamps if available
        word_timestamps = []
        for segment in result["segments"]:
            if "words" in segment:
                for word in segment["words"]:
                    word_timestamps.append(
                        {
                            "word": word["word"],
                            "start": word["start"],
                            "end": word["end"],
                        }
                    )

        transcription = {
            "text": result["text"].strip(),
            "language": result["language"],
            "segments": segments,
            "word_timestamps": word_timestamps,
        }

        logger.info(
            "Transcribed audio",
            audio_path=audio_path,
            language=transcription["language"],
            duration=segments[-1]["end"] if segments else 0,
        )

        return transcription

    def segment_audio(
        self,
        audio_path: str,
        segment_duration: float = 30.0,
    ) -> list[dict]:
        """Segment audio into chunks."""
        y, sr = librosa.load(audio_path, sr=self.sample_rate)
        total_duration = librosa.get_duration(y=y, sr=sr)

        segments = []
        start_time = 0.0
        segment_index = 0

        while start_time < total_duration:
            end_time = min(start_time + segment_duration, total_duration)

            start_sample = int(start_time * sr)
            end_sample = int(end_time * sr)
            segment_audio = y[start_sample:end_sample]

            segments.append(
                {
                    "segment_index": segment_index,
                    "start_time": start_time,
                    "end_time": end_time,
                    "audio": segment_audio,
                    "sample_rate": sr,
                }
            )

            start_time = end_time
            segment_index += 1

        logger.info(
            "Segmented audio",
            audio_path=audio_path,
            num_segments=len(segments),
        )
        return segments

    def audio_to_bytes(
        self,
        audio: np.ndarray,
        sample_rate: int,
        format: str = "WAV",
    ) -> bytes:
        """Convert audio array to bytes."""
        buffer = io.BytesIO()
        sf.write(buffer, audio, sample_rate, format=format)
        buffer.seek(0)
        return buffer.read()

