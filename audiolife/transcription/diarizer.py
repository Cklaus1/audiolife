"""Speaker diarization service for the AudioLife application."""

import os
import json
import logging
import numpy as np
from typing import Dict, Any, List, Optional, Tuple
import time
import torch
import uuid
from pathlib import Path
from scipy.spatial.distance import cosine

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

try:
    from pyannote.audio import Pipeline
    from pyannote.audio.pipelines.utils.hook import ProgressHook
    from pyannote.core import Segment, Annotation
    PYANNOTE_AVAILABLE = True
except ImportError:
    logger.warning("pyannote.audio not available, using mock implementation")
    PYANNOTE_AVAILABLE = False

class Diarizer:
    """Speaker diarization service that identifies different speakers in audio."""

    def __init__(self, min_confidence: float = 0.75):
        """Initialize the diarizer.

        Args:
            min_confidence: The minimum confidence score for speaker identification.
        """
        self.min_confidence = min_confidence
        self.model = None
        self.known_speakers = {}  # Dictionary mapping speaker embeddings to names
        self.speaker_embeddings = {}  # Store embeddings for each speaker ID
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

    def load_model(self) -> None:
        """Load the diarization model."""
        if not PYANNOTE_AVAILABLE:
            logger.warning("pyannote.audio not available, using mock implementation")
            # Simulate loading time for mock implementation
            time.sleep(1)
            logger.info("Mock diarization model ready")
            return

        logger.info("Loading diarization model...")
        start_time = time.time()

        try:
            # Access token is needed for HuggingFace models
            # In a production app, this would be securely stored
            use_auth_token = os.environ.get("HF_TOKEN", None)

            if use_auth_token:
                # Use the actual pyannote.audio model
                self.model = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1",
                    use_auth_token=use_auth_token
                )

                # Move model to appropriate device
                self.model.to(self.device)

                load_time = time.time() - start_time
                logger.info(f"Diarization model loaded successfully in {load_time:.2f} seconds")
            else:
                logger.warning("No HuggingFace token found, using mock implementation")
        except Exception as e:
            logger.error(f"Failed to load model: {str(e)}")
            logger.warning("Falling back to mock implementation")

    def diarize(self, audio_path: str) -> List[Dict[str, Any]]:
        """Perform speaker diarization on an audio file.

        Args:
            audio_path: Path to the audio file to diarize.

        Returns:
            A list of segment dictionaries with speaker information.
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        if self.model is None:
            self.load_model()

        logger.info(f"Diarizing {audio_path}...")
        start_time = time.time()

        # If pyannote is not available or model loading failed, use mock implementation
        if not PYANNOTE_AVAILABLE or self.model is None:
            logger.warning("Using mock diarization implementation")
            return self._generate_mock_segments(audio_path)

        try:
            # Process audio with pyannote diarization pipeline
            with ProgressHook() as hook:
                diarization = self.model(audio_path, hooks=[hook])

            # Convert pyannote result to our format
            segments = []

            # Process each speaker turn in the diarization
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                segments.append({
                    "start": turn.start,
                    "end": turn.end,
                    "speaker": speaker,
                    "confidence": 0.9  # pyannote doesn't provide confidence scores directly
                })

            # Extract speaker embeddings for later speaker identification
            embeddings = self.model.model.embeddings(audio_path) if hasattr(self.model, "model") else None
            if embeddings:
                # Store speaker embeddings
                for speaker in diarization.labels():
                    speaker_turns = [turn for turn, _, spk in diarization.itertracks(yield_label=True) if spk == speaker]
                    if speaker_turns:
                        # Calculate average embedding for this speaker
                        speaker_embedding = np.mean([embeddings.crop(turn) for turn in speaker_turns], axis=0)
                        self.speaker_embeddings[speaker] = speaker_embedding

            diarize_time = time.time() - start_time
            logger.info(f"Diarization completed in {diarize_time:.2f} seconds, found {len(segments)} segments with {len(set(s['speaker'] for s in segments))} speakers")

            return sorted(segments, key=lambda x: x["start"])

        except Exception as e:
            logger.error(f"Diarization failed: {str(e)}")
            logger.warning("Falling back to mock diarization data")
            return self._generate_mock_segments(audio_path)

    def _generate_mock_segments(self, audio_path: str) -> List[Dict[str, Any]]:
        """Generate mock diarization segments for demonstration or fallback purposes.

        Args:
            audio_path: Path to the audio file.

        Returns:
            A list of segment dictionaries with speaker information.
        """
        logger.warning("Using mock diarization data")
        return [
            {"start": 0.0, "end": 3.0, "speaker": "SPEAKER_0", "confidence": 0.92},
            {"start": 3.2, "end": 6.5, "speaker": "SPEAKER_0", "confidence": 0.89},
            {"start": 6.8, "end": 12.0, "speaker": "SPEAKER_1", "confidence": 0.95},
            {"start": 12.5, "end": 18.0, "speaker": "SPEAKER_1", "confidence": 0.91},
            {"start": 18.5, "end": 25.0, "speaker": "SPEAKER_0", "confidence": 0.88}
        ]

    def load_known_speakers(self, speakers_path: str) -> None:
        """Load known speakers from a JSON file.

        Args:
            speakers_path: Path to the JSON file containing known speakers.
        """
        if os.path.exists(speakers_path):
            try:
                with open(speakers_path, "r") as f:
                    speakers_data = json.load(f)

                # Store known speakers with their embeddings
                for speaker in speakers_data:
                    if "embedding" in speaker and "name" in speaker:
                        # Convert embedding from JSON to numpy array
                        if isinstance(speaker["embedding"], list):
                            embedding = np.array(speaker["embedding"])
                            self.known_speakers[speaker["name"]] = embedding
                        elif isinstance(speaker["embedding"], str):
                            # If embedding is stored as base64 or other format
                            # would need conversion code here
                            pass

                logger.info(f"Loaded {len(self.known_speakers)} known speakers")
            except Exception as e:
                logger.error(f"Error loading known speakers: {str(e)}")

    def identify_speakers(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Identify known speakers in diarization segments.

        Args:
            segments: A list of diarization segments.

        Returns:
            A list of segments with identified speaker names where possible.
        """
        identified_segments = []
        unknown_count = {}  # Counter for unknown speakers

        for segment in segments:
            speaker_id = segment["speaker"]

            # Try to identify this speaker
            if self.known_speakers and speaker_id in self.speaker_embeddings:
                # Get the embedding for this speaker
                embedding = self.speaker_embeddings[speaker_id]

                # Find the closest match in known speakers
                best_match = None
                best_score = float('inf')  # Lower is better for cosine distance

                for name, known_embedding in self.known_speakers.items():
                    # Calculate similarity (use cosine distance, lower is more similar)
                    if embedding is not None and known_embedding is not None:
                        try:
                            similarity = cosine(embedding, known_embedding)
                            if similarity < best_score:
                                best_score = similarity
                                best_match = name
                        except Exception as e:
                            logger.error(f"Error calculating speaker similarity: {str(e)}")

                # Use the match if it's confident enough (cosine distance < 0.4 is usually a good threshold)
                if best_match and best_score < 0.4:
                    segment["name"] = best_match
                    segment["known"] = True
                    segment["match_score"] = 1.0 - best_score  # Convert to a score where higher is better
                else:
                    # No good match found
                    if speaker_id not in unknown_count:
                        unknown_count[speaker_id] = len(unknown_count)
                    segment["name"] = f"Speaker {unknown_count[speaker_id] + 1}"  # 1-based indexing for UI
                    segment["known"] = False
                    segment["match_score"] = 0.0
            else:
                # No embeddings available, just use speaker ID
                if speaker_id not in unknown_count:
                    unknown_count[speaker_id] = len(unknown_count)
                segment["name"] = f"Speaker {unknown_count[speaker_id] + 1}"  # 1-based indexing for UI
                segment["known"] = False
                segment["match_score"] = 0.0

            identified_segments.append(segment)

        return identified_segments

    def merge_transcription_with_diarization(self, transcription: Dict[str, Any],
                                             diarization: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Merge transcription and diarization results.

        Args:
            transcription: The transcription result dictionary.
            diarization: The diarization result list.

        Returns:
            A merged dictionary with speaker information added to transcription segments.
        """
        merged = transcription.copy()
        merged_segments = []

        # For each transcription segment, find the overlapping diarization segment
        for trans_segment in transcription["segments"]:
            # Find the diarization segment with the greatest overlap
            best_overlap = 0
            best_segment = None

            for diar_segment in diarization:
                # Calculate overlap between segments
                overlap_start = max(trans_segment["start"], diar_segment["start"])
                overlap_end = min(trans_segment["end"], diar_segment["end"])
                overlap = max(0, overlap_end - overlap_start)

                if overlap > best_overlap:
                    best_overlap = overlap
                    best_segment = diar_segment

            # Add speaker information to the transcription segment
            if best_segment is not None:
                trans_segment["speaker"] = best_segment["speaker"]
                trans_segment["speaker_name"] = best_segment["name"]
                trans_segment["speaker_known"] = best_segment.get("known", False)
                trans_segment["speaker_confidence"] = best_segment["confidence"]
            else:
                # No overlap found, use default
                trans_segment["speaker"] = "UNKNOWN"
                trans_segment["speaker_name"] = "Unknown Speaker"
                trans_segment["speaker_known"] = False
                trans_segment["speaker_confidence"] = 0.0

            merged_segments.append(trans_segment)

        merged["segments"] = merged_segments

        return merged

    def save_speaker_embedding(self, name: str, audio_path: str, start_time: float, end_time: float) -> bool:
        """Extract and save a speaker embedding from an audio segment.

        Args:
            name: Name of the speaker.
            audio_path: Path to the audio file.
            start_time: Start time of the segment in seconds.
            end_time: End time of the segment in seconds.

        Returns:
            True if successful, False otherwise.
        """
        if not PYANNOTE_AVAILABLE or self.model is None:
            logger.warning("Cannot save speaker embedding: pyannote not available")
            return False

        try:
            # Extract embedding from the specified segment
            embeddings = self.model.model.embeddings(audio_path)
            segment = Segment(start_time, end_time)
            embedding = embeddings.crop(segment)

            # Save to known speakers
            self.known_speakers[name] = embedding

            # Save to speakers file (would need to know the path)
            # This would be handled through the Config service

            return True
        except Exception as e:
            logger.error(f"Error saving speaker embedding: {str(e)}")
            return False
