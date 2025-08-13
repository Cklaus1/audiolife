"""Main entry point for the AudioLife application."""

import streamlit as st
import os
import sys
from pathlib import Path

# Add the parent directory to the path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audiolife.ui.app import AudioLifeApp
from audiolife.services.config import Config
from audiolife.services.pipeline import ProcessingPipeline
from audiolife.services.recording import RecordingService
from audiolife.utils.mic_monitor import TrayIconMonitor
from audiolife.utils.voice_commands import HotkeyManager

def main():
    """Run the AudioLife application."""
    # Initialize services
    config = Config()
    settings = config.load_settings()
    
    # Set up recording service
    recordings_dir = settings["recordings"]["storage_dir"]
    recording_service = RecordingService(storage_dir=recordings_dir)
    
    # Set up processing pipeline
    pipeline = ProcessingPipeline(config_dir=config.config_dir)
    
    # Set up tray icon monitor
    tray_monitor = TrayIconMonitor()
    tray_monitor.start()
    
    # Set up voice command hotkey
    def handle_voice_command(command, timestamp):
        st.session_state.voice_commands = st.session_state.get("voice_commands", [])
        st.session_state.voice_commands.append({
            "command": command,
            "timestamp": timestamp
        })
        print(f"Stored voice command bookmark: {command} at {timestamp}")
    
    hotkey_manager = HotkeyManager(command_callback=handle_voice_command)
    hotkey_manager.register_hotkey()
    
    # Start the Streamlit app
    app = AudioLifeApp(
        config=config,
        recording_service=recording_service,
        pipeline=pipeline,
        tray_monitor=tray_monitor,
        hotkey_manager=hotkey_manager
    )
    app.run()
    
    # Clean up when the app is closed
    tray_monitor.stop()
    hotkey_manager.unregister_hotkey()

if __name__ == "__main__":
    main()