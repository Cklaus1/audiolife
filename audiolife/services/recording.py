"""Recording service for the AudioLife application."""

import os
import json
import time
import datetime
import logging
from typing import Dict, Any, List, Optional, Tuple
import tempfile
import uuid

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Audio processing imports
try:
    from pydub import AudioSegment
    import wave
    import contextlib
    AUDIO_LIBS_AVAILABLE = True
except ImportError:
    logger.warning("Audio processing libraries not available, using mock implementation")
    AUDIO_LIBS_AVAILABLE = False

# Note: In a real implementation, we would import pyaudio, wave, etc.
# For now, we'll create a mockup that simulates the recording process

class RecordingService:
    """Service for recording and importing audio."""
    
    def __init__(self, storage_dir: str):
        """Initialize the recording service.
        
        Args:
            storage_dir: Directory to store recordings.
        """
        self.storage_dir = storage_dir
        os.makedirs(storage_dir, exist_ok=True)
        self.current_recording = None
        
    def start_recording(self) -> Dict[str, Any]:
        """Start a new recording.
        
        Returns:
            A dictionary with recording information.
        """
        # In a real implementation, this would initialize pyaudio and start recording
        recording_id = str(uuid.uuid4())
        timestamp = datetime.datetime.now().isoformat()
        
        recording_info = {
            "id": recording_id,
            "title": f"Recording {timestamp}",
            "date": timestamp,
            "duration": 0,  # Will be updated when recording is stopped
            "file_path": os.path.join(self.storage_dir, f"{recording_id}.wav"),
            "size": 0,  # Will be updated when recording is stopped
            "status": "recording"
        }
        
        self.current_recording = recording_info
        
        return recording_info
    
    def stop_recording(self) -> Optional[Dict[str, Any]]:
        """Stop the current recording.
        
        Returns:
            The updated recording information, or None if no recording is in progress.
        """
        if self.current_recording is None:
            return None
            
        # In a real implementation, this would stop pyaudio and save the recording
        # For mockup purposes, we'll create an empty file
        with open(self.current_recording["file_path"], "wb") as f:
            # Write an empty WAV file header
            f.write(b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x44\xac\x00\x00\x88\x58\x01\x00\x02\x00\x10\x00data\x00\x00\x00\x00")
        
        # Update recording information
        recording_duration = 60  # Simulate a 60-second recording
        self.current_recording["duration"] = recording_duration
        self.current_recording["size"] = os.path.getsize(self.current_recording["file_path"])
        self.current_recording["status"] = "completed"
        
        result = self.current_recording
        self.current_recording = None
        
        return result
    
    def import_audio(self, file_path: str) -> Dict[str, Any]:
        """Import an audio file with support for multiple formats.

        Args:
            file_path: Path to the audio file to import.

        Returns:
            A dictionary with recording information.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Audio file not found: {file_path}")

        # Generate a new ID
        recording_id = str(uuid.uuid4())

        # Determine the source file extension and normalize it
        file_ext = os.path.splitext(file_path)[1].lower()
        if not file_ext:
            file_ext = ".wav"  # Default to .wav if no extension

        # Define supported extensions and their handling
        simple_copy_extensions = [".wav", ".mp3", ".ogg", ".flac"]
        conversion_needed_extensions = [".m4a", ".aac", ".wma", ".aiff", ".alac", ".opus"]

        # Target path in storage
        target_ext = file_ext if file_ext in simple_copy_extensions else ".wav"
        new_file_path = os.path.join(self.storage_dir, f"{recording_id}{target_ext}")

        try:
            # Process the audio file based on its format
            if AUDIO_LIBS_AVAILABLE:
                # For formats that need conversion, use pydub
                if file_ext in conversion_needed_extensions:
                    logger.info(f"Converting {file_ext} file to WAV format")
                    try:
                        # Load audio file with pydub (handles multiple formats)
                        audio = AudioSegment.from_file(file_path)

                        # Export to WAV format for maximum compatibility
                        audio.export(new_file_path, format="wav")
                        logger.info(f"Converted {file_path} to WAV format at {new_file_path}")
                    except Exception as e:
                        logger.error(f"Error converting audio: {str(e)}")
                        # Fall back to simple file copy
                        with open(file_path, "rb") as src, open(new_file_path, "wb") as dst:
                            dst.write(src.read())
                else:
                    # Simple file copy for already supported formats
                    with open(file_path, "rb") as src, open(new_file_path, "wb") as dst:
                        dst.write(src.read())
            else:
                # If audio libraries aren't available, just copy the file
                with open(file_path, "rb") as src, open(new_file_path, "wb") as dst:
                    dst.write(src.read())

            # Get file metadata
            file_size = os.path.getsize(new_file_path)
            file_date = datetime.datetime.fromtimestamp(os.path.getmtime(file_path)).isoformat()

            # Get accurate duration if possible
            duration = self._get_audio_duration(new_file_path)

            recording_info = {
                "id": recording_id,
                "title": os.path.basename(file_path),
                "date": file_date,
                "duration": duration,
                "file_path": new_file_path,
                "original_format": file_ext[1:] if file_ext.startswith(".") else file_ext,
                "size": file_size,
                "status": "imported"
            }

            logger.info(f"Imported audio file: {os.path.basename(file_path)} ({self.get_size_str(file_size)})")
            return recording_info

        except Exception as e:
            logger.error(f"Error importing audio file: {str(e)}")
            # Clean up any partial files
            if os.path.exists(new_file_path):
                try:
                    os.remove(new_file_path)
                except:
                    pass
            raise

    def _get_audio_duration(self, file_path: str) -> int:
        """Get the duration of an audio file in seconds.

        Args:
            file_path: Path to the audio file.

        Returns:
            Duration in seconds.
        """
        try:
            if not AUDIO_LIBS_AVAILABLE:
                # Fall back to size-based approximation
                file_size = os.path.getsize(file_path)
                return max(1, file_size // 16000)  # Rough approximation

            # Check file extension
            file_ext = os.path.splitext(file_path)[1].lower()

            if file_ext == ".wav":
                # Use wave module for WAV files (most accurate)
                with contextlib.closing(wave.open(file_path, 'r')) as wf:
                    frames = wf.getnframes()
                    rate = wf.getframerate()
                    duration = frames / float(rate)
                    return int(duration)
            else:
                # Use pydub for other formats
                audio = AudioSegment.from_file(file_path)
                return int(len(audio) / 1000)  # pydub duration is in milliseconds

        except Exception as e:
            logger.error(f"Error getting audio duration: {str(e)}")
            # Fall back to size-based approximation
            file_size = os.path.getsize(file_path)
            return max(1, file_size // 16000)  # Rough approximation
    
    def get_duration_str(self, seconds: int) -> str:
        """Convert a duration in seconds to a human-readable string.
        
        Args:
            seconds: Duration in seconds.
            
        Returns:
            A string in the format "HH:MM:SS".
        """
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            return f"{minutes:02d}:{seconds:02d}"
    
    def get_size_str(self, bytes: int) -> str:
        """Convert a size in bytes to a human-readable string.
        
        Args:
            bytes: Size in bytes.
            
        Returns:
            A string in the format "X.XX MB".
        """
        if bytes < 1024:
            return f"{bytes} B"
        elif bytes < 1024 * 1024:
            return f"{bytes / 1024:.2f} KB"
        elif bytes < 1024 * 1024 * 1024:
            return f"{bytes / (1024 * 1024):.2f} MB"
        else:
            return f"{bytes / (1024 * 1024 * 1024):.2f} GB"
