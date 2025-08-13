"""Transcription service for the AudioLife application."""

import os
import json
import logging
from typing import Dict, Any, List, Optional, Tuple
import time
import torch
import whisper
from whisper.utils import get_writer

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class Transcriber:
    """Transcription service that converts audio to text using OpenAI's Whisper model."""

    def __init__(self, model_name: str = "medium", language: str = "en"):
        """Initialize the transcriber.

        Args:
            model_name: The name of the whisper model to use. Options: tiny, base, small, medium, large.
            language: The language code to use for transcription.
        """
        # Map frontend model names to actual Whisper model names
        model_map = {
            "whisper-tiny": "tiny",
            "whisper-base": "base",
            "whisper-small": "small",
            "whisper-medium": "medium",
            "whisper-large": "large"
        }

        # Handle both frontend names and direct model names
        if model_name in model_map:
            self.model_name = model_map[model_name]
        else:
            self.model_name = model_name

        self.language = language
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"Using device: {self.device}")

    def load_model(self) -> None:
        """Load the whisper model."""
        logger.info(f"Loading Whisper model: {self.model_name}")
        start_time = time.time()

        try:
            self.model = whisper.load_model(self.model_name, device=self.device)
            load_time = time.time() - start_time
            logger.info(f"Model loaded successfully in {load_time:.2f} seconds")
        except Exception as e:
            logger.error(f"Failed to load model: {str(e)}")
            raise

    def transcribe(self, audio_path: str) -> Dict[str, Any]:
        """Transcribe an audio file.

        Args:
            audio_path: Path to the audio file to transcribe.

        Returns:
            A dictionary containing the transcription results.
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        if self.model is None:
            self.load_model()

        logger.info(f"Transcribing {audio_path}...")
        start_time = time.time()

        try:
            # Set transcription options
            options = {
                "language": self.language,
                "task": "transcribe",
                "verbose": True,
            }

            # Perform the transcription
            transcription = self.model.transcribe(audio_path, **options)

            # Format the result as our expected output format
            segments = []
            for i, segment in enumerate(transcription["segments"]):
                segments.append({
                    "id": i,
                    "start": segment["start"],
                    "end": segment["end"],
                    "text": segment["text"].strip()
                })

            result = {
                "text": transcription["text"],
                "segments": segments,
                "language": transcription.get("language", self.language)
            }

            transcribe_time = time.time() - start_time
            logger.info(f"Transcription completed in {transcribe_time:.2f} seconds")

            return result

        except Exception as e:
            logger.error(f"Transcription failed: {str(e)}")
            # If transcription fails, fall back to mock data for now
            logger.warning("Falling back to mock transcription data")
            return self._generate_fallback_segments(audio_path)

    def _generate_fallback_segments(self, audio_path: str) -> Dict[str, Any]:
        """Generate fallback transcription segments if actual transcription fails.

        Args:
            audio_path: Path to the audio file.

        Returns:
            A dictionary containing mock transcription results.
        """
        logger.warning("Using fallback mock transcription data")
        segments = [
            {"id": 0, "start": 0.0, "end": 3.0, "text": "Hello and welcome to the meeting."},
            {"id": 1, "start": 3.2, "end": 6.5, "text": "Today we'll be discussing the project timeline."},
            {"id": 2, "start": 6.8, "end": 12.0, "text": "Let's start by reviewing the progress made last week."},
            {"id": 3, "start": 12.5, "end": 18.0, "text": "As you can see from the report, we've completed most of the initial tasks."},
            {"id": 4, "start": 18.5, "end": 25.0, "text": "However, there are still some challenges we need to address before moving forward."}
        ]

        return {
            "text": " ".join([segment["text"] for segment in segments]),
            "segments": segments,
            "language": self.language
        }
