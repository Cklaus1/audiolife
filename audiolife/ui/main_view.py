"""Main view component for the AudioLife application."""

import streamlit as st
from typing import Dict, Any, List, Optional, Tuple
import datetime
import pandas as pd
import io
import plotly.express as px
import plotly.graph_objects as go

from audiolife.services.config import Config
from audiolife.services.pipeline import ProcessingPipeline
from audiolife.services.recording import RecordingService
from audiolife.services.export import ExportService
from audiolife.services.integrations import EvernoteIntegration, OutlookIntegration
from audiolife.utils.mic_monitor import TrayIconMonitor
from audiolife.utils.voice_commands import HotkeyManager

class MainView:
    """Main view component for the AudioLife application."""
    
    def __init__(self, config: Optional[Config] = None,
                recording_service: Optional[RecordingService] = None,
                pipeline: Optional[ProcessingPipeline] = None,
                tray_monitor: Optional[TrayIconMonitor] = None,
                hotkey_manager: Optional[HotkeyManager] = None):
        """Initialize the main view.
        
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
        self.export_service = ExportService()
        self.tray_monitor = tray_monitor
        self.hotkey_manager = hotkey_manager
        
        # Initialize integrations
        settings = self.config.load_settings()
        
        evernote_config = settings["integrations"]["evernote"]
        self.evernote = EvernoteIntegration(
            auth_token=evernote_config.get("auth_token") if evernote_config.get("enabled") else None
        )
        
        outlook_config = settings["integrations"]["outlook"]
        self.outlook = OutlookIntegration(
            email=outlook_config.get("email") if outlook_config.get("enabled") else None
        )
    
    def render(self):
        """Render the main view."""
        # Check if we're in recording mode
        if st.session_state.get("is_recording") and st.session_state.get("current_recording"):
            self.render_recording_mode()
            return
            
        # Check if a recording is selected
        if "current_recording" in st.session_state and st.session_state.current_recording:
            self.render_recording_view()
        else:
            self.render_dashboard()
    
    def render_dashboard(self):
        """Render the dashboard when no recording is selected."""
        st.title("Welcome to AudioLife")
        
        # Calculate statistics from recordings
        total_recordings = len(st.session_state.get("recordings", []))
        total_hours = sum(rec.get("duration", 0) for rec in st.session_state.get("recordings", [])) / 3600
        known_speakers = set()
        
        for recording in st.session_state.get("recordings", []):
            # Check if we have processing results for this recording
            results = self.pipeline.get_processing_results(recording.get("id"))
            if results and "speaker_stats" in results and "speakers" in results["speaker_stats"]:
                for speaker in results["speaker_stats"]["speakers"]:
                    if speaker.get("known", False):
                        known_speakers.add(speaker.get("name"))
        
        # Statistics section
        st.header("Statistics")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Recordings", str(total_recordings))
        with col2:
            st.metric("Hours Recorded", f"{total_hours:.1f}")
        with col3:
            st.metric("Known Speakers", str(len(known_speakers)))
        
        # Recent recordings
        st.header("Recent Recordings")
        
        if total_recordings > 0:
            # Sort recordings by date (newest first)
            sorted_recordings = sorted(
                st.session_state.get("recordings", []), 
                key=lambda x: x.get("date", ""), 
                reverse=True
            )
            
            # Take the 5 most recent
            recent_recordings = sorted_recordings[:5]
            
            # Display in a nice format
            for idx, recording in enumerate(recent_recordings):
                col1, col2, col3, col4 = st.columns([3, 2, 2, 1])
                with col1:
                    title = recording.get("title", f"Recording {idx+1}")
                    st.write(f"**{title}**")
                
                with col2:
                    date_str = self._format_date(recording.get("date", ""))
                    st.write(date_str)
                
                with col3:
                    duration_str = self.recording_service.get_duration_str(recording.get("duration", 0))
                    size_str = self.recording_service.get_size_str(recording.get("size", 0))
                    st.write(f"{duration_str} • {size_str}")
                
                with col4:
                    if st.button("Open", key=f"open_{idx}"):
                        st.session_state.current_recording = recording
                        st.experimental_rerun()
        else:
            st.info("No recordings available yet. Create a new recording or import audio.")
        
        # Quick actions
        st.header("Quick Actions")
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("Start New Recording", use_container_width=True):
                # Call the sidebar's method to start a new recording
                sidebar = st.session_state.get("_sidebar")
                if sidebar:
                    sidebar.start_new_recording()
                else:
                    st.error("Sidebar not available. Please refresh the page.")
        
        with col2:
            if st.button("Import Audio File", use_container_width=True):
                # Call the sidebar's method to import audio
                sidebar = st.session_state.get("_sidebar")
                if sidebar:
                    sidebar.import_audio()
                else:
                    st.error("Sidebar not available. Please refresh the page.")
        
        with col3:
            if st.button("Manage Keywords", use_container_width=True):
                # Set state to show keyword management
                st.session_state.show_keywords = True
                st.experimental_rerun()
    
    def render_recording_mode(self):
        """Render the view when actively recording."""
        recording = st.session_state.current_recording
        
        st.title("Recording in Progress")
        
        # Recording info
        st.header(recording['title'])
        
        # Timer and controls
        col1, col2 = st.columns(2)
        
        with col1:
            # Calculate elapsed time
            start_time = datetime.datetime.fromisoformat(recording['date'])
            elapsed = datetime.datetime.now() - start_time
            elapsed_str = self.recording_service.get_duration_str(int(elapsed.total_seconds()))
            
            # Display timer with animation
            st.markdown(f"""
            <div style="display: flex; align-items: center;">
                <div style="color: red; font-size: 24px; margin-right: 10px;">●</div>
                <div style="font-size: 36px; font-weight: bold;">{elapsed_str}</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            if st.button("Stop Recording", use_container_width=True):
                # Call the sidebar's method to stop recording
                sidebar = st.session_state.get("_sidebar")
                if sidebar:
                    sidebar.stop_recording()
                else:
                    st.error("Sidebar not available. Please refresh the page.")
        
        # Voice command section
        st.header("Voice Commands")
        st.info("Press Ctrl+Shift+B to activate voice command detection, then say a command like 'bookmark' or 'note this'.")
        
        # Display recent voice commands if any
        voice_commands = st.session_state.get("voice_commands", [])
        if voice_commands:
            st.subheader("Recent Voice Commands")
            for idx, cmd in enumerate(voice_commands[-5:]):
                cmd_time = datetime.datetime.fromtimestamp(cmd["timestamp"]).strftime("%H:%M:%S")
                st.write(f"**{cmd_time}**: {cmd['command']}")
        
        # Manual bookmark section
        st.header("Add Manual Bookmark")
        
        col1, col2 = st.columns(2)
        
        with col1:
            bookmark_text = st.text_input("Bookmark text")
        
        with col2:
            if st.button("Add Bookmark", use_container_width=True):
                if bookmark_text:
                    # Add the bookmark
                    st.session_state.voice_commands = st.session_state.get("voice_commands", [])
                    st.session_state.voice_commands.append({
                        "command": bookmark_text,
                        "timestamp": datetime.datetime.now().timestamp()
                    })
                    st.success(f"Added bookmark: {bookmark_text}")
                    st.experimental_rerun()
                else:
                    st.error("Bookmark text cannot be empty")
    
    def render_recording_view(self):
        """Render the view for a selected recording."""
        recording = st.session_state.current_recording
        
        # Header with recording info
        st.title(recording.get('title', 'Recording'))
        
        date_str = self._format_date(recording.get('date', ''))
        duration_str = self.recording_service.get_duration_str(recording.get('duration', 0))
        size_str = self.recording_service.get_size_str(recording.get('size', 0))
        
        st.caption(f"Recorded on {date_str} • {duration_str} • {size_str}")
        
        # Check if we have processing results for this recording
        results = self.pipeline.get_processing_results(recording.get('id'))
        
        # Show processing status if still in progress
        if not results or results.get('status') == 'processing':
            progress = results.get('progress', 0) if results else 0
            st.progress(progress / 100)
            st.info(f"Processing audio... {progress}% complete")
            return
        elif results.get('status') == 'error':
            st.error(f"Error processing audio: {results.get('error', 'Unknown error')}")
            return
        
        # Audio player
        st.header("Audio")
        
        # In a real implementation, this would use st.audio to play the audio file
        # For mockup purposes, we'll just show a placeholder
        st.audio(recording.get('file_path', ''), format='audio/wav')
        
        # Show sentiment timeline if available
        if 'sentiment' in results and 'timeline' in results['sentiment']:
            self.render_sentiment_timeline(results['sentiment']['timeline'])
        
        # Keyword bookmarks if available
        if 'bookmarks' in results and 'bookmarks' in results['bookmarks'] and results['bookmarks']['bookmarks']:
            self.render_keyword_bookmarks(results['bookmarks']['bookmarks'])
        
        # Tabs for different views
        tabs = st.tabs(["Transcript", "Speaker Analytics", "Sentiment", "Summary", "Export"])
        
        with tabs[0]:
            self.render_transcript_tab(recording, results)
        
        with tabs[1]:
            self.render_speaker_analytics_tab(recording, results)
        
        with tabs[2]:
            self.render_sentiment_tab(recording, results)
        
        with tabs[3]:
            self.render_summary_tab(recording, results)
        
        with tabs[4]:
            self.render_export_tab(recording, results)
    
    def render_sentiment_timeline(self, timeline: List[Dict[str, Any]]):
        """Render the sentiment timeline visualization.
        
        Args:
            timeline: The sentiment timeline data.
        """
        # Create a simple bar to represent the sentiment timeline
        st.write("**Sentiment Timeline**")
        
        # Create a container for the timeline
        timeline_container = st.container()
        
        # Calculate the total duration
        total_duration = timeline[-1]['end'] if timeline else 0
        
        # Create columns for each segment
        cols = timeline_container.columns(len(timeline))
        
        # Create color blocks for each segment
        for i, segment in enumerate(timeline):
            width = (segment['end'] - segment['start']) / total_duration
            sentiment = segment['sentiment']
            
            with cols[i]:
                st.markdown(f"""
                <div style="
                    height: 20px;
                    background-color: {segment['color']};
                    width: 100%;
                    margin: 0;
                    padding: 0;
                    cursor: pointer;
                    title="{sentiment:.2f} ({self.recording_service.get_duration_str(int(segment['start']))} - {self.recording_service.get_duration_str(int(segment['end']))})";
                "></div>
                """, unsafe_allow_html=True)
    
    def render_keyword_bookmarks(self, bookmarks: List[Dict[str, Any]]):
        """Render the keyword bookmarks visualization.
        
        Args:
            bookmarks: The keyword bookmarks data.
        """
        if not bookmarks:
            return
            
        st.write("**Keyword Bookmarks**")
        
        # Group bookmarks by category
        bookmarks_by_category = {}
        for bookmark in bookmarks:
            category = bookmark.get('category', 'Other')
            if category not in bookmarks_by_category:
                bookmarks_by_category[category] = []
            bookmarks_by_category[category].append(bookmark)
        
        # Create tabs for each category
        category_tabs = st.tabs(list(bookmarks_by_category.keys()))
        
        for i, (category, category_bookmarks) in enumerate(bookmarks_by_category.items()):
            with category_tabs[i]:
                for bookmark in category_bookmarks:
                    # Create a card for each bookmark
                    with st.container():
                        st.markdown(f"""
                        <div style="
                            border-left: 5px solid {bookmark.get('color', '#FF5733')};
                            padding-left: 10px;
                            margin-bottom: 10px;
                        ">
                            <strong>{bookmark.get('keyword')}</strong> at {self.recording_service.get_duration_str(int(bookmark.get('start_time', 0)))}
                        </div>
                        """, unsafe_allow_html=True)
                        st.write(bookmark.get('text', ''))
    
    def render_transcript_tab(self, recording: Dict[str, Any], results: Dict[str, Any]):
        """Render the transcript tab.
        
        Args:
            recording: Recording metadata.
            results: Processing results.
        """
        st.subheader("Transcript")
        
        if 'transcript' not in results:
            st.info("Transcript not available.")
            return
        
        transcript = results['transcript']
        
        # Create a container for the transcript
        transcript_container = st.container()
        
        with transcript_container:
            for segment in transcript['segments']:
                # Get the speaker name
                speaker = segment.get('speaker_name', 'Speaker')
                
                # Format the timestamp
                timestamp = self.recording_service.get_duration_str(int(segment.get('start', 0)))
                
                # Determine the speaker color
                if 'speaker_known' in segment and segment['speaker_known']:
                    speaker_color = "#33FF57"  # Green for known speakers
                else:
                    speaker_color = "#3357FF"  # Blue for unknown speakers
                
                # Display the segment
                st.markdown(f"""
                <div style="margin-bottom: 10px;">
                    <span style="color: #888888;">[{timestamp}]</span>
                    <span style="color: {speaker_color}; font-weight: bold;">{speaker}:</span>
                    {segment.get('text', '')}
                </div>
                """, unsafe_allow_html=True)
        
        # Edit transcript button
        if st.button("Edit Transcript"):
            st.info("Transcript editing is not implemented in this mockup.")
    
    def render_speaker_analytics_tab(self, recording: Dict[str, Any], results: Dict[str, Any]):
        """Render the speaker analytics tab.
        
        Args:
            recording: Recording metadata.
            results: Processing results.
        """
        st.subheader("Speaker Analytics")
        
        if 'speaker_stats' not in results or 'speakers' not in results['speaker_stats']:
            st.info("Speaker analytics not available.")
            return
        
        speakers = results['speaker_stats']['speakers']
        
        if not speakers:
            st.info("No speakers detected in the recording.")
            return
        
        # Convert to pandas DataFrame for easier analysis
        speakers_df = pd.DataFrame(speakers)
        
        # Display speaker stats in a table
        st.write("**Speaker Statistics**")
        
        # Format the DataFrame for display
        display_df = speakers_df.copy()
        display_df['total_time'] = display_df['total_time'].map(lambda x: self.recording_service.get_duration_str(int(x)))
        display_df['speaking_percentage'] = display_df['speaking_percentage'].map(lambda x: f"{x:.1f}%")
        display_df['avg_words_per_turn'] = display_df['avg_words_per_turn'].map(lambda x: f"{x:.1f}")
        
        # Rename columns for display
        display_df = display_df.rename(columns={
            'name': 'Speaker',
            'total_time': 'Speaking Time',
            'speaking_percentage': 'Share',
            'turn_count': 'Turns',
            'avg_words_per_turn': 'Avg Words/Turn',
            'interruptions': 'Interruptions'
        })
        
        # Select columns to display
        display_columns = ['Speaker', 'Speaking Time', 'Share', 'Turns', 'Avg Words/Turn', 'Interruptions']
        st.dataframe(display_df[display_columns], use_container_width=True)
        
        # Visualizations
        st.write("**Speaking Time Distribution**")
        
        # Create a simple bar chart for speaking percentages
        fig = px.bar(
            speakers_df, 
            x='name', 
            y='speaking_percentage',
            labels={'name': 'Speaker', 'speaking_percentage': 'Speaking Share (%)'},
            color='name'
        )
        st.plotly_chart(fig, use_container_width=True)
        
        # Export button
        if st.button("Export Speaker Analytics to CSV"):
            # In a real implementation, this would actually save the file
            csv_path = self.export_service.export_to_csv(recording, results['transcript'])
            st.success(f"Speaker analytics exported to CSV: {csv_path}")
    
    def render_sentiment_tab(self, recording: Dict[str, Any], results: Dict[str, Any]):
        """Render the sentiment analysis tab.
        
        Args:
            recording: Recording metadata.
            results: Processing results.
        """
        st.subheader("Sentiment Timeline")
        
        if 'sentiment' not in results or 'timeline' not in results['sentiment']:
            st.info("Sentiment analysis not available.")
            return
        
        timeline = results['sentiment']['timeline']
        
        if not timeline:
            st.info("No sentiment data available for this recording.")
            return
        
        # Convert to pandas DataFrame for easier analysis
        timeline_df = pd.DataFrame(timeline)
        
        # Detailed timeline visualization
        st.write("**Detailed Sentiment Analysis**")
        
        # Create a line chart for sentiment over time
        fig = px.line(
            timeline_df,
            x='start',
            y='sentiment',
            labels={'start': 'Time (seconds)', 'sentiment': 'Sentiment Score'},
            title='Sentiment Over Time'
        )
        
        # Add a horizontal line at 0 (neutral sentiment)
        fig.add_shape(
            type='line',
            x0=timeline_df['start'].min(),
            y0=0,
            x1=timeline_df['end'].max(),
            y1=0,
            line=dict(color='gray', dash='dash')
        )
        
        # Set y-axis range to -1 to 1
        fig.update_yaxes(range=[-1, 1])
        
        # Add colored background to indicate sentiment regions
        fig.add_shape(
            type='rect',
            x0=timeline_df['start'].min(),
            y0=0,
            x1=timeline_df['end'].max(),
            y1=1,
            fillcolor='rgba(0, 255, 0, 0.1)',
            line=dict(width=0)
        )
        
        fig.add_shape(
            type='rect',
            x0=timeline_df['start'].min(),
            y0=-1,
            x1=timeline_df['end'].max(),
            y1=0,
            fillcolor='rgba(255, 0, 0, 0.1)',
            line=dict(width=0)
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Sentiment distribution
        st.write("**Sentiment Distribution**")
        
        # Calculate sentiment stats
        positive_segments = sum(1 for s in timeline if s['sentiment'] > 0.2)
        negative_segments = sum(1 for s in timeline if s['sentiment'] < -0.2)
        neutral_segments = len(timeline) - positive_segments - negative_segments
        
        # Create a pie chart
        labels = ['Positive', 'Neutral', 'Negative']
        values = [positive_segments, neutral_segments, negative_segments]
        colors = ['#00FF00', '#FFFF00', '#FF0000']
        
        fig = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            marker=dict(colors=colors)
        )])
        
        st.plotly_chart(fig, use_container_width=True)
    
    def render_summary_tab(self, recording: Dict[str, Any], results: Dict[str, Any]):
        """Render the summary tab.
        
        Args:
            recording: Recording metadata.
            results: Processing results.
        """
        st.subheader("AI Summary")
        
        if 'summary' not in results:
            st.info("Summary not available.")
            return
        
        summary = results['summary']
        
        # Display the summary
        st.write("**Summary**")
        st.write(summary.get('summary', 'No summary available.'))
        
        # Display key points
        st.write("**Key Points**")
        key_points = summary.get('key_points', [])
        for point in key_points:
            st.markdown(f"- {point}")
        
        # Display action items
        st.write("**Action Items**")
        action_items = summary.get('action_items', [])
        for item in action_items:
            st.markdown(f"- {item}")
        
        # Check for suggested actions
        if 'suggested_actions' in results and results['suggested_actions']:
            st.write("**Suggested Actions**")
            
            for action in results['suggested_actions']:
                action_name = action.get('action')
                description = action.get('description')
                
                if action_name == 'calendar':
                    if st.button("Create Calendar Event", key="btn_calendar"):
                        self._create_calendar_event(recording, summary)
                
                elif action_name == 'evernote':
                    if st.button("Export to Evernote", key="btn_evernote"):
                        self._export_to_evernote(recording, summary)
                
                elif action_name == 'csv':
                    if st.button("Export to CSV", key="btn_csv"):
                        csv_path = self.export_service.export_to_csv(recording, results['transcript'])
                        st.success(f"Exported to CSV: {csv_path}")
                
                elif action_name == 'speaker_analytics':
                    if st.button("View Speaker Analytics", key="btn_analytics"):
                        # Switch to the Speaker Analytics tab
                        st.session_state.active_tab = 1
                        st.experimental_rerun()
                
                elif action_name == 'review_transcript':
                    if st.button("Review Transcript", key="btn_review"):
                        # Switch to the Transcript tab
                        st.session_state.active_tab = 0
                        st.experimental_rerun()
    
    def render_export_tab(self, recording: Dict[str, Any], results: Dict[str, Any]):
        """Render the export tab.
        
        Args:
            recording: Recording metadata.
            results: Processing results.
        """
        st.subheader("Export Options")
        
        # Check if we have the necessary data
        if 'transcript' not in results:
            st.info("Transcript data needed for export is not available.")
            return
        
        # Export options
        export_options = [
            {"format": "Text File (.txt)", "key": "txt", "function": self.export_service.export_to_text},
            {"format": "PDF Document (.pdf)", "key": "pdf", "function": self.export_service.export_to_pdf},
            {"format": "Word Document (.docx)", "key": "docx", "function": self.export_service.export_to_docx},
            {"format": "CSV Data (.csv)", "key": "csv", "function": self.export_service.export_to_csv}
        ]
        
        if st.session_state.settings["integrations"]["evernote"]["enabled"]:
            export_options.append({"format": "Evernote Note", "key": "evernote", "function": self._export_to_evernote})
            
        if st.session_state.settings["integrations"]["outlook"]["enabled"]:
            export_options.append({"format": "Outlook Calendar Event", "key": "calendar", "function": self._create_calendar_event})
        
        selected_format = st.selectbox(
            "Select Export Format", 
            [opt["format"] for opt in export_options],
            key="export_format"
        )
        
        # Find the selected option
        selected_option = next((opt for opt in export_options if opt["format"] == selected_format), None)
        
        # Export content options
        col1, col2 = st.columns(2)
        
        with col1:
            include_transcript = st.checkbox("Include transcript", value=True)
            
        with col2:
            include_summary = st.checkbox("Include summary", value=True)
            
        # Export button
        if st.button("Export", use_container_width=True):
            if selected_option:
                if selected_option["key"] in ["evernote", "calendar"]:
                    # Handle special integrations
                    result = selected_option["function"](recording, results.get("summary", {}))
                    if result:
                        st.success(f"Exported to {selected_option['format']} successfully!")
                else:
                    # Handle file exports
                    output_file = selected_option["function"](
                        recording, 
                        results["transcript"], 
                        include_summary=include_summary
                    )
                    st.success(f"Exported to {output_file}")
            else:
                st.error("Invalid export format selected.")
    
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
    
    def _export_to_evernote(self, recording: Dict[str, Any], summary: Dict[str, Any]) -> bool:
        """Export a recording to Evernote.
        
        Args:
            recording: Recording metadata.
            summary: Summary data.
            
        Returns:
            True if export was successful, False otherwise.
        """
        try:
            # In a real implementation, this would create an actual Evernote note
            title = f"Meeting Notes: {recording.get('title', 'Recording')}"
            
            # Create HTML content
            content = f"""
            <h1>{title}</h1>
            <p><strong>Date:</strong> {self._format_date(recording.get('date', ''))}</p>
            <p><strong>Duration:</strong> {self.recording_service.get_duration_str(recording.get('duration', 0))}</p>
            
            <h2>Summary</h2>
            <p>{summary.get('summary', 'No summary available.')}</p>
            
            <h2>Key Points</h2>
            <ul>
            """
            
            for point in summary.get('key_points', []):
                content += f"<li>{point}</li>\n"
            
            content += """
            </ul>
            
            <h2>Action Items</h2>
            <ul>
            """
            
            for item in summary.get('action_items', []):
                content += f"<li>{item}</li>\n"
                
            content += "</ul>"
            
            # Create the note
            tags = ["AudioLife", "Meeting Notes"]
            self.evernote.create_note(title, content, tags)
            
            return True
        except Exception as e:
            st.error(f"Error exporting to Evernote: {str(e)}")
            return False
    
    def _create_calendar_event(self, recording: Dict[str, Any], summary: Dict[str, Any]) -> bool:
        """Create a calendar event in Outlook.
        
        Args:
            recording: Recording metadata.
            summary: Summary data.
            
        Returns:
            True if event creation was successful, False otherwise.
        """
        try:
            # In a real implementation, this would create an actual Outlook event
            subject = f"Follow-up: {recording.get('title', 'Recording')}"
            
            # Create event description
            description = f"""
            Follow-up for meeting recorded on {self._format_date(recording.get('date', ''))}
            
            Summary:
            {summary.get('summary', 'No summary available.')}
            
            Action Items:
            """
            
            for item in summary.get('action_items', []):
                description += f"- {item}\n"
            
            # Set start and end time for the event
            start_time = datetime.datetime.now() + datetime.timedelta(days=1)
            start_time = start_time.replace(hour=10, minute=0, second=0, microsecond=0)
            end_time = start_time + datetime.timedelta(hours=1)
            
            # Create the event
            self.outlook.create_event(
                subject=subject,
                start_time=start_time,
                end_time=end_time,
                description=description
            )
            
            return True
        except Exception as e:
            st.error(f"Error creating calendar event: {str(e)}")
            return False