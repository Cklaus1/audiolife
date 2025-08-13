"""Processing pipeline for the AudioLife application."""

import os
import json
import time
from typing import Dict, Any, List, Optional, Tuple, Callable
import threading

from audiolife.transcription.transcriber import Transcriber
from audiolife.transcription.diarizer import Diarizer
from audiolife.analysis.sentiment import SentimentAnalyzer
from audiolife.analysis.keywords import KeywordDetector
from audiolife.analysis.speaker_analytics import SpeakerAnalytics
from audiolife.services.summarizer import Summarizer
from audiolife.utils.rules import RuleEngine

class ProcessingPipeline:
    """Manages the audio processing pipeline."""
    
    def __init__(self, config_dir: str):
        """Initialize the processing pipeline.
        
        Args:
            config_dir: Directory containing configuration files.
        """
        self.config_dir = config_dir
        self.transcriber = Transcriber()
        self.diarizer = Diarizer()
        self.sentiment_analyzer = SentimentAnalyzer()
        self.keyword_detector = KeywordDetector()
        self.speaker_analytics = SpeakerAnalytics()
        self.summarizer = Summarizer()
        self.rule_engine = RuleEngine()
        
        # Load keywords from config
        keywords_path = os.path.join(config_dir, "keywords.json")
        if os.path.exists(keywords_path):
            self.keyword_detector.load_keywords(keywords_path)
            
        # Load known speakers from config
        speakers_path = os.path.join(config_dir, "speakers.json")
        if os.path.exists(speakers_path):
            self.diarizer.load_known_speakers(speakers_path)
            
        self.results_cache = {}  # Cache for processing results
        
    def process_audio(self, recording_id: str, audio_path: str, 
                     callback: Optional[Callable[[str, Dict[str, Any]], None]] = None) -> None:
        """Process an audio file asynchronously.
        
        Args:
            recording_id: ID of the recording.
            audio_path: Path to the audio file.
            callback: Optional callback function that will be called with status updates.
        """
        # Start a thread to process the audio
        thread = threading.Thread(target=self._process_audio_thread, 
                                 args=(recording_id, audio_path, callback))
        thread.daemon = True
        thread.start()
        
    def _process_audio_thread(self, recording_id: str, audio_path: str, 
                             callback: Optional[Callable[[str, Dict[str, Any]], None]]) -> None:
        """Internal thread function for audio processing.
        
        Args:
            recording_id: ID of the recording.
            audio_path: Path to the audio file.
            callback: Optional callback function that will be called with status updates.
        """
        try:
            # Initialize results dictionary
            results = {
                "recording_id": recording_id,
                "status": "processing",
                "progress": 0,
                "stages": {}
            }
            
            # Update status to the callback if provided
            if callback:
                callback("started", results)
            
            # Stage 1: Transcription
            results["status"] = "transcribing"
            results["progress"] = 10
            if callback:
                callback("progress", results)
                
            transcript = self.transcriber.transcribe(audio_path)
            results["stages"]["transcription"] = {
                "status": "completed",
                "timestamp": time.time()
            }
            results["progress"] = 30
            if callback:
                callback("progress", results)
            
            # Stage 2: Diarization
            results["status"] = "diarizing"
            results["progress"] = 40
            if callback:
                callback("progress", results)
                
            diarization = self.diarizer.diarize(audio_path)
            identified_speakers = self.diarizer.identify_speakers(diarization)
            merged_transcript = self.diarizer.merge_transcription_with_diarization(transcript, identified_speakers)
            
            results["stages"]["diarization"] = {
                "status": "completed",
                "timestamp": time.time()
            }
            results["progress"] = 50
            if callback:
                callback("progress", results)
            
            # Stage 3: Sentiment Analysis
            results["status"] = "analyzing_sentiment"
            results["progress"] = 60
            if callback:
                callback("progress", results)
                
            sentiment = self.sentiment_analyzer.analyze_transcript(merged_transcript)
            sentiment_timeline = self.sentiment_analyzer.render_sentiment_timeline(sentiment)
            
            results["stages"]["sentiment"] = {
                "status": "completed",
                "timestamp": time.time()
            }
            results["progress"] = 70
            if callback:
                callback("progress", results)
            
            # Stage 4: Keyword Detection
            results["status"] = "detecting_keywords"
            results["progress"] = 75
            if callback:
                callback("progress", results)
                
            bookmarks = self.keyword_detector.detect_keywords(merged_transcript)
            
            results["stages"]["keywords"] = {
                "status": "completed",
                "timestamp": time.time()
            }
            results["progress"] = 80
            if callback:
                callback("progress", results)
            
            # Stage 5: Speaker Analytics
            results["status"] = "analyzing_speakers"
            results["progress"] = 85
            if callback:
                callback("progress", results)
                
            speaker_stats = self.speaker_analytics.analyze_speakers(merged_transcript)
            
            results["stages"]["speaker_analytics"] = {
                "status": "completed",
                "timestamp": time.time()
            }
            results["progress"] = 90
            if callback:
                callback("progress", results)
            
            # Stage 6: Summarization
            results["status"] = "summarizing"
            results["progress"] = 95
            if callback:
                callback("progress", results)
                
            summary = self.summarizer.generate_summary(merged_transcript)
            
            results["stages"]["summarization"] = {
                "status": "completed",
                "timestamp": time.time()
            }
            
            # Stage 7: Rule Evaluation
            context = {
                "transcript": merged_transcript,
                "summary": summary["summary"],
                "key_points": summary["key_points"],
                "action_items": summary["action_items"],
                "sentiment": sentiment_timeline,
                "bookmarks": bookmarks["bookmarks"],
                "speakers": speaker_stats["speakers"]
            }
            
            suggested_actions = self.rule_engine.evaluate_rules(context)
            
            # Update the final results
            results["status"] = "completed"
            results["progress"] = 100
            results["transcript"] = merged_transcript
            results["sentiment"] = sentiment_timeline
            results["bookmarks"] = bookmarks
            results["speaker_stats"] = speaker_stats
            results["summary"] = summary
            results["suggested_actions"] = suggested_actions
            results["completed_at"] = time.time()
            
            # Cache the results
            self.results_cache[recording_id] = results
            
            # Notify the callback of completion
            if callback:
                callback("completed", results)
                
        except Exception as e:
            # Handle errors
            error_message = str(e)
            print(f"Error processing audio: {error_message}")
            
            results = {
                "recording_id": recording_id,
                "status": "error",
                "error": error_message,
                "progress": 0
            }
            
            # Notify the callback of the error
            if callback:
                callback("error", results)
    
    def get_processing_results(self, recording_id: str) -> Optional[Dict[str, Any]]:
        """Get the processing results for a recording.
        
        Args:
            recording_id: ID of the recording.
            
        Returns:
            The processing results, or None if not available.
        """
        return self.results_cache.get(recording_id)
    
    def clear_cache(self, recording_id: Optional[str] = None) -> None:
        """Clear the processing cache.
        
        Args:
            recording_id: Optional ID of the recording to clear. If None, clears all.
        """
        if recording_id is None:
            self.results_cache.clear()
        elif recording_id in self.results_cache:
            del self.results_cache[recording_id]
