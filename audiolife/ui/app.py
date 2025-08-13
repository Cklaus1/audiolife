"""Main Streamlit application for AudioLife."""

import streamlit as st
from typing import Dict, List, Any, Optional
import os

from audiolife.ui.sidebar import Sidebar
from audiolife.ui.main_view import MainView
from audiolife.services.config import Config
from audiolife.services.pipeline import ProcessingPipeline
from audiolife.services.recording import RecordingService
from audiolife.utils.mic_monitor import TrayIconMonitor
from audiolife.utils.voice_commands import HotkeyManager

class AudioLifeApp:
    """Main application class for AudioLife."""

    def __init__(self, config: Optional[Config] = None, 
                recording_service: Optional[RecordingService] = None,
                pipeline: Optional[ProcessingPipeline] = None,
                tray_monitor: Optional[TrayIconMonitor] = None,
                hotkey_manager: Optional[HotkeyManager] = None):
        """Initialize the application.
        
        Args:
            config: Configuration service instance.
            recording_service: Recording service instance.
            pipeline: Processing pipeline instance.
            tray_monitor: Tray icon monitor instance.
            hotkey_manager: Hotkey manager instance.
        """
        self.config = config or Config()
        self.recording_service = recording_service or RecordingService(self.config.config_dir)
        self.pipeline = pipeline or ProcessingPipeline(self.config.config_dir)
        self.tray_monitor = tray_monitor
        self.hotkey_manager = hotkey_manager
        
    def setup(self):
        """Setup the Streamlit application."""
        st.set_page_config(
            page_title="AudioLife",
            page_icon="🎙️",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
        # Initialize session state if needed
        if "recordings" not in st.session_state:
            st.session_state.recordings = self.config.load_recordings()
        if "current_recording" not in st.session_state:
            st.session_state.current_recording = None
        if "settings" not in st.session_state:
            st.session_state.settings = self.config.load_settings()
        if "voice_commands" not in st.session_state:
            st.session_state.voice_commands = []
            
    def run(self):
        """Run the Streamlit application."""
        self.setup()
        
        # Create sidebar and main view
        sidebar = Sidebar(
            config=self.config,
            recording_service=self.recording_service,
            pipeline=self.pipeline
        )
        
        main_view = MainView(
            config=self.config,
            recording_service=self.recording_service,
            pipeline=self.pipeline,
            tray_monitor=self.tray_monitor,
            hotkey_manager=self.hotkey_manager
        )
        
        # Render the sidebar
        with st.sidebar:
            sidebar.render()
            
        # Render the main view
        main_view.render()