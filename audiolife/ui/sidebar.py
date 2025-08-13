"""Sidebar component for the AudioLife application."""

import streamlit as st
import os
from typing import List, Dict, Any, Optional
import datetime

from audiolife.services.config import Config
from audiolife.services.pipeline import ProcessingPipeline
from audiolife.services.recording import RecordingService

class Sidebar:
    """Sidebar component for the AudioLife application."""
    
    def __init__(self, config: Optional[Config] = None,
                 recording_service: Optional[RecordingService] = None,
                 pipeline: Optional[ProcessingPipeline] = None):
        """Initialize the sidebar.
        
        Args:
            config: Configuration service instance.
            recording_service: Recording service instance.
            pipeline: Processing pipeline instance.
        """
        self.config = config or Config()
        self.recording_service = recording_service or RecordingService(self.config.config_dir)
        self.pipeline = pipeline or ProcessingPipeline(self.config.config_dir)
        
    def render(self):
        """Render the sidebar."""
        st.title("🎙️ AudioLife")
        
        # Add recording section
        st.header("Recordings")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("New Recording", use_container_width=True):
                self.start_new_recording()

        # Add file uploader for audio import
        self.import_audio()
        
        # Display recordings list
        if "recordings" in st.session_state and st.session_state.recordings:
            self.render_recordings_list()
        else:
            st.info("No recordings available. Create a new recording or import audio.")
        
        # Keyword management section
        with st.expander("Keywords"):
            self.render_keyword_manager()
        
        # Settings section
        with st.expander("Settings"):
            self.render_settings()
    
    def start_new_recording(self):
        """Start a new recording."""
        # In a real implementation, this would interact with the recording service
        recording_info = self.recording_service.start_recording()
        
        # Add the recording to the session state
        st.session_state.recordings.append(recording_info)
        
        # Update the recordings file
        self.config.save_recordings(st.session_state.recordings)
        
        st.session_state.is_recording = True
        st.session_state.current_recording = recording_info
        st.info("Recording started!")
        st.rerun()
    
    def stop_recording(self):
        """Stop the current recording."""
        if st.session_state.get("is_recording"):
            recording_info = self.recording_service.stop_recording()
            
            if recording_info:
                # Update the recording in the session state
                for i, recording in enumerate(st.session_state.recordings):
                    if recording["id"] == recording_info["id"]:
                        st.session_state.recordings[i] = recording_info
                        break
                
                # Update the recordings file
                self.config.save_recordings(st.session_state.recordings)
                
                # Start processing the recording
                self.pipeline.process_audio(
                    recording_info["id"], 
                    recording_info["file_path"],
                    callback=self._process_callback
                )
                
                st.session_state.is_recording = False
                st.success("Recording stopped and processing started!")
                st.rerun()
    
    def import_audio(self):
        """Import audio from a file using Streamlit's file uploader."""
        st.sidebar.markdown("### Upload Audio File")
        uploaded_file = st.sidebar.file_uploader("Choose an audio file",
                                    type=["wav", "mp3", "m4a", "ogg", "flac", "aac", "wma", "aiff", "alac", "opus"],
                                    key="audio_uploader")

        if uploaded_file is not None:
            # Create a temporary file to save the uploaded content
            import tempfile
            import uuid

            # Create a temporary file
            temp_dir = tempfile.gettempdir()
            temp_file_path = os.path.join(temp_dir, f"upload_{uuid.uuid4()}{os.path.splitext(uploaded_file.name)[1]}")

            # Save the uploaded file content to the temporary file
            with open(temp_file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            try:
                # Import the file
                recording_info = self.recording_service.import_audio(temp_file_path)

                # Add the recording to the session state
                st.session_state.recordings.append(recording_info)

                # Update the recordings file
                self.config.save_recordings(st.session_state.recordings)

                # Start processing the recording
                self.pipeline.process_audio(
                    recording_info["id"],
                    recording_info["file_path"],
                    callback=self._process_callback
                )

                st.sidebar.success(f"Imported audio: {recording_info['title']}")

                # Remove temp file after import
                os.remove(temp_file_path)

                st.rerun()
            except Exception as e:
                st.sidebar.error(f"Error importing audio: {str(e)}")
                # Clean up temp file on error
                if os.path.exists(temp_file_path):
                    os.remove(temp_file_path)
    
    def render_recordings_list(self):
        """Render the list of recordings."""
        # Sort recordings by date (newest first)
        sorted_recordings = sorted(
            st.session_state.recordings, 
            key=lambda x: x.get("date", ""), 
            reverse=True
        )
        
        for idx, recording in enumerate(sorted_recordings):
            # Create a clickable item for each recording
            title = recording.get("title", f"Recording {idx+1}")
            date_str = self._format_date(recording.get("date", ""))
            duration_str = self.recording_service.get_duration_str(recording.get("duration", 0))
            
            # Get processing status if available
            status = ""
            results = self.pipeline.get_processing_results(recording["id"])
            if results:
                if results["status"] == "completed":
                    status = "✅ "
                elif results["status"] == "error":
                    status = "❌ "
                elif results["status"] == "processing":
                    status = f"⏳ {results.get('progress', 0)}% "
            
            # Display the recording item
            if st.button(f"{status}{title} - {date_str} ({duration_str})", key=f"rec_{idx}"):
                st.session_state.current_recording = recording
                st.rerun()
    
    def render_keyword_manager(self):
        """Render the keyword management UI."""
        st.subheader("Keyword Bookmarks")
        
        # Load the current keywords
        keywords = self.config.load_keywords()
        
        # Display existing keywords
        if keywords:
            st.write("Current keywords:")
            for idx, keyword in enumerate(keywords):
                col1, col2, col3 = st.columns([3, 2, 1])
                with col1:
                    st.text(keyword["text"])
                with col2:
                    st.text(keyword["category"])
                with col3:
                    if st.button("🗑️", key=f"del_kw_{idx}"):
                        # Remove the keyword
                        keywords.pop(idx)
                        self.config.save_keywords(keywords)
                        st.success(f"Removed keyword: {keyword['text']}")
                        st.rerun()
        
        # Add new keyword form
        st.write("Add new keyword:")
        
        col1, col2 = st.columns(2)
        
        with col1:
            new_keyword = st.text_input("Keyword text", key="new_keyword_text")
            
        with col2:
            categories = ["Task", "Highlight", "Question", "Important", "Custom"]
            new_category = st.selectbox("Category", categories, key="new_keyword_category")
        
        col1, col2 = st.columns(2)
        
        with col1:
            colors = ["#FF5733", "#33FF57", "#3357FF", "#F3FF33", "#FF33F3"]
            new_color = st.color_picker("Color", colors[categories.index(new_category) % len(colors)], key="new_keyword_color")
            
        with col2:
            if st.button("Add Keyword", use_container_width=True):
                if new_keyword:
                    # Add the new keyword
                    keywords.append({
                        "text": new_keyword,
                        "category": new_category,
                        "color": new_color
                    })
                    self.config.save_keywords(keywords)
                    st.success(f"Added keyword: {new_keyword}")
                    st.rerun()
                else:
                    st.error("Keyword text cannot be empty")
    
    def render_settings(self):
        """Render the settings section."""
        settings = st.session_state.settings
        
        # Transcription settings
        st.subheader("Transcription")
        settings["transcription"]["auto_transcribe"] = st.checkbox(
            "Auto-transcribe new recordings", 
            value=settings["transcription"].get("auto_transcribe", True)
        )
        
        model_options = ["whisper-tiny", "whisper-base", "whisper-small", "whisper-medium", "whisper-large"]
        settings["transcription"]["model"] = st.selectbox(
            "Transcription model",
            model_options,
            index=model_options.index(settings["transcription"].get("model", "whisper-medium"))
        )
        
        # Speaker Recognition settings
        st.subheader("Speaker Recognition")
        settings["speaker_recognition"]["enabled"] = st.checkbox(
            "Auto-identify known speakers", 
            value=settings["speaker_recognition"].get("enabled", True)
        )
        
        settings["speaker_recognition"]["min_confidence"] = st.slider(
            "Minimum confidence",
            min_value=0.1,
            max_value=1.0,
            value=settings["speaker_recognition"].get("min_confidence", 0.75),
            step=0.05
        )
        
        # Integrations settings
        st.subheader("Integrations")
        
        # Evernote
        settings["integrations"]["evernote"]["enabled"] = st.checkbox(
            "Evernote Sync", 
            value=settings["integrations"]["evernote"].get("enabled", False)
        )
        
        if settings["integrations"]["evernote"]["enabled"]:
            settings["integrations"]["evernote"]["auth_token"] = st.text_input(
                "Evernote API Token",
                value=settings["integrations"]["evernote"].get("auth_token", ""),
                type="password"
            )
        
        # Outlook
        settings["integrations"]["outlook"]["enabled"] = st.checkbox(
            "Outlook Calendar", 
            value=settings["integrations"]["outlook"].get("enabled", False)
        )
        
        if settings["integrations"]["outlook"]["enabled"]:
            settings["integrations"]["outlook"]["email"] = st.text_input(
                "Outlook Email",
                value=settings["integrations"]["outlook"].get("email", "")
            )
            settings["integrations"]["outlook"]["password"] = st.text_input(
                "Outlook Password",
                value=settings["integrations"]["outlook"].get("password", ""),
                type="password"
            )
        
        # Save settings button
        if st.button("Save Settings"):
            self.config.save_settings(settings)
            st.session_state.settings = settings
            st.success("Settings saved!")
    
    def _format_date(self, date_str: str) -> str:
        """Format a date string for display.
        
        Args:
            date_str: ISO format date string.
            
        Returns:
            A formatted date string.
        """
        try:
            date = datetime.datetime.fromisoformat(date_str)
            return date.strftime("%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            return "Unknown date"
    
    def _process_callback(self, status: str, results: Dict[str, Any]) -> None:
        """Handle processing status updates.
        
        Args:
            status: The current status (started, progress, completed, error).
            results: The processing results dictionary.
        """
        # In a real implementation, this would update the UI
        # For now, just print the status
        print(f"Processing callback: {status} - {results.get('progress', 0)}%")