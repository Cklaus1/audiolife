"""Configuration service for the AudioLife application."""

import os
import json
from typing import Dict, Any, Optional
from pathlib import Path

class Config:
    """Configuration service for the AudioLife application."""
    
    def __init__(self, config_dir: Optional[str] = None):
        """Initialize the configuration service.
        
        Args:
            config_dir: The directory to store configuration files. If None, uses the default.
        """
        if config_dir is None:
            # Use default location - in user's home directory
            self.config_dir = os.path.join(str(Path.home()), ".audiolife")
        else:
            self.config_dir = config_dir
            
        # Create config directory if it doesn't exist
        os.makedirs(self.config_dir, exist_ok=True)
        
        # Path to main settings file
        self.settings_path = os.path.join(self.config_dir, "settings.json")
        
        # Path to the speakers database
        self.speakers_path = os.path.join(self.config_dir, "speakers.json")
        
        # Path to the recordings database
        self.recordings_path = os.path.join(self.config_dir, "recordings.json")
        
        # Path to the keywords database
        self.keywords_path = os.path.join(self.config_dir, "keywords.json")
        
        # Initialize files if they don't exist
        self._ensure_config_files_exist()
    
    def _ensure_config_files_exist(self):
        """Ensure all configuration files exist, creating them with defaults if needed."""
        # Settings file
        if not os.path.exists(self.settings_path):
            default_settings = {
                "transcription": {
                    "auto_transcribe": True,
                    "model": "whisper-medium",
                    "language": "en"
                },
                "speaker_recognition": {
                    "enabled": True,
                    "min_confidence": 0.75
                },
                "recordings": {
                    "storage_dir": os.path.join(self.config_dir, "recordings"),
                    "auto_backup": False,
                    "backup_dir": ""
                },
                "integrations": {
                    "evernote": {
                        "enabled": False,
                        "auth_token": ""
                    },
                    "outlook": {
                        "enabled": False,
                        "email": "",
                        "password": ""
                    }
                },
                "ui": {
                    "theme": "light",
                    "sidebar_collapsed": False
                }
            }
            with open(self.settings_path, "w") as f:
                json.dump(default_settings, f, indent=2)
                
        # Speakers file
        if not os.path.exists(self.speakers_path):
            default_speakers = []
            with open(self.speakers_path, "w") as f:
                json.dump(default_speakers, f, indent=2)
                
        # Recordings file
        if not os.path.exists(self.recordings_path):
            default_recordings = []
            with open(self.recordings_path, "w") as f:
                json.dump(default_recordings, f, indent=2)
                
        # Keywords file
        if not os.path.exists(self.keywords_path):
            default_keywords = [
                {"text": "action item", "category": "Task", "color": "#FF5733"},
                {"text": "follow up", "category": "Task", "color": "#FF5733"},
                {"text": "deadline", "category": "Task", "color": "#FF5733"},
                {"text": "important", "category": "Highlight", "color": "#33FF57"},
                {"text": "next steps", "category": "Task", "color": "#FF5733"}
            ]
            with open(self.keywords_path, "w") as f:
                json.dump(default_keywords, f, indent=2)
                
        # Create recordings directory if it doesn't exist
        os.makedirs(os.path.join(self.config_dir, "recordings"), exist_ok=True)
    
    def load_settings(self) -> Dict[str, Any]:
        """Load settings from the settings file.
        
        Returns:
            The settings dictionary.
        """
        with open(self.settings_path, "r") as f:
            return json.load(f)
    
    def save_settings(self, settings: Dict[str, Any]) -> None:
        """Save settings to the settings file.
        
        Args:
            settings: The settings dictionary to save.
        """
        with open(self.settings_path, "w") as f:
            json.dump(settings, f, indent=2)
    
    def load_speakers(self) -> list:
        """Load speakers from the speakers file.
        
        Returns:
            The list of speakers.
        """
        with open(self.speakers_path, "r") as f:
            return json.load(f)
    
    def save_speakers(self, speakers: list) -> None:
        """Save speakers to the speakers file.
        
        Args:
            speakers: The list of speakers to save.
        """
        with open(self.speakers_path, "w") as f:
            json.dump(speakers, f, indent=2)
    
    def load_recordings(self) -> list:
        """Load recordings from the recordings file.
        
        Returns:
            The list of recordings.
        """
        with open(self.recordings_path, "r") as f:
            return json.load(f)
    
    def save_recordings(self, recordings: list) -> None:
        """Save recordings to the recordings file.
        
        Args:
            recordings: The list of recordings to save.
        """
        with open(self.recordings_path, "w") as f:
            json.dump(recordings, f, indent=2)
    
    def load_keywords(self) -> list:
        """Load keywords from the keywords file.
        
        Returns:
            The list of keywords.
        """
        with open(self.keywords_path, "r") as f:
            return json.load(f)
    
    def save_keywords(self, keywords: list) -> None:
        """Save keywords to the keywords file.
        
        Args:
            keywords: The list of keywords to save.
        """
        with open(self.keywords_path, "w") as f:
            json.dump(keywords, f, indent=2)
