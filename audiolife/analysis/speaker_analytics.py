"""Speaker analytics module for the AudioLife application."""

import os
import json
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import csv

class SpeakerAnalytics:
    """Analyzes speaker patterns in transcribed audio."""
    
    def __init__(self):
        """Initialize the speaker analytics module."""
        pass
    
    def analyze_speakers(self, transcript: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze speaker patterns in a transcript.
        
        Args:
            transcript: The transcript dictionary with speaker information.
            
        Returns:
            A dictionary with speaker analytics.
        """
        if not transcript["segments"]:
            return {"error": "No transcript segments available"}
            
        print("Analyzing speaker patterns...")
        
        # Extract all unique speakers
        speakers = {}
        for segment in transcript["segments"]:
            if "speaker" in segment:
                speaker_id = segment["speaker"]
                speaker_name = segment.get("speaker_name", speaker_id)
                
                if speaker_id not in speakers:
                    speakers[speaker_id] = {
                        "id": speaker_id,
                        "name": speaker_name,
                        "total_time": 0,
                        "word_count": 0,
                        "turn_count": 0,
                        "interruptions": 0,
                        "segments": []
                    }
                
                # Add segment to speaker's segments
                speakers[speaker_id]["segments"].append(segment)
                
                # Update speaker stats
                speakers[speaker_id]["total_time"] += segment["end"] - segment["start"]
                speakers[speaker_id]["word_count"] += len(segment["text"].split())
                speakers[speaker_id]["turn_count"] += 1
        
        # Calculate speaking time percentage and average words per turn
        total_time = sum([speaker["total_time"] for speaker in speakers.values()])
        
        for speaker_id, speaker in speakers.items():
            if total_time > 0:
                speaker["speaking_percentage"] = (speaker["total_time"] / total_time) * 100
            else:
                speaker["speaking_percentage"] = 0
                
            if speaker["turn_count"] > 0:
                speaker["avg_words_per_turn"] = speaker["word_count"] / speaker["turn_count"]
            else:
                speaker["avg_words_per_turn"] = 0
        
        # Detect interruptions (overlapping speech)
        # For this mockup, we'll use a simple heuristic - if a segment starts less than 0.5 seconds
        # after the previous segment ends, it's considered an interruption
        segments = sorted(transcript["segments"], key=lambda x: x["start"])
        
        for i in range(1, len(segments)):
            prev_segment = segments[i-1]
            curr_segment = segments[i]
            
            if "speaker" in curr_segment and "speaker" in prev_segment:
                if curr_segment["speaker"] != prev_segment["speaker"]:
                    time_gap = curr_segment["start"] - prev_segment["end"]
                    if time_gap < 0.5 and time_gap > -0.5:  # Allow for slight overlap
                        speakers[curr_segment["speaker"]]["interruptions"] += 1
        
        # Convert to list for easier consumption by the UI
        speaker_list = list(speakers.values())
        
        # Remove segments from the result to avoid circular references
        for speaker in speaker_list:
            speaker.pop("segments")
        
        return {"speakers": speaker_list}
    
    def export_to_csv(self, analytics: Dict[str, Any], output_path: str) -> None:
        """Export speaker analytics to a CSV file.
        
        Args:
            analytics: The speaker analytics dictionary.
            output_path: Path to the output CSV file.
        """
        if "speakers" not in analytics:
            raise ValueError("Invalid analytics data: no speakers found")
            
        # Convert to pandas DataFrame for easy CSV export
        df = pd.DataFrame(analytics["speakers"])
        
        # Select and rename columns for the CSV
        export_columns = {
            "name": "Speaker",
            "total_time": "Total Speaking Time (s)",
            "speaking_percentage": "Speaking Share (%)",
            "turn_count": "Number of Turns",
            "avg_words_per_turn": "Avg Words per Turn",
            "word_count": "Total Words",
            "interruptions": "Interruptions"
        }
        
        df_export = df[export_columns.keys()].rename(columns=export_columns)
        
        # Export to CSV
        df_export.to_csv(output_path, index=False)
        
        print(f"Speaker analytics exported to {output_path}")
