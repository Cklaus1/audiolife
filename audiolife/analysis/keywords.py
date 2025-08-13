"""Keyword detection module for the AudioLife application."""

import os
import json
from typing import Dict, Any, List, Optional, Tuple
import re

class KeywordDetector:
    """Detects keywords in transcribed audio."""
    
    def __init__(self, keywords: Optional[List[Dict[str, Any]]] = None):
        """Initialize the keyword detector.
        
        Args:
            keywords: Optional list of keyword dictionaries with 'text', 'category', and 'color'.
        """
        self.keywords = keywords or []
        
    def load_keywords(self, keywords_path: str) -> None:
        """Load keywords from a JSON file.
        
        Args:
            keywords_path: Path to the JSON file containing keywords.
        """
        if os.path.exists(keywords_path):
            with open(keywords_path, "r") as f:
                self.keywords = json.load(f)
                
    def detect_keywords(self, transcript: Dict[str, Any]) -> Dict[str, Any]:
        """Detect keywords in a transcript.
        
        Args:
            transcript: The transcript dictionary with segments.
            
        Returns:
            A dictionary with keyword occurrences.
        """
        if not self.keywords:
            return {"bookmarks": []}
            
        print("Detecting keywords...")
        
        # Create regex patterns for each keyword
        # Use word boundaries to ensure we match whole words
        patterns = {keyword["text"]: re.compile(r'\b' + re.escape(keyword["text"]) + r'\b', re.IGNORECASE) 
                  for keyword in self.keywords}
        
        # Find occurrences in each segment
        bookmarks = []
        for segment in transcript["segments"]:
            text = segment["text"]
            segment_bookmarks = []
            
            for keyword in self.keywords:
                keyword_text = keyword["text"]
                pattern = patterns[keyword_text]
                
                # Find all matches in this segment
                for match in pattern.finditer(text):
                    # Get the start and end character positions of the match
                    start_pos = match.start()
                    end_pos = match.end()
                    
                    # Get the full sentence containing the keyword
                    # For simplicity, we'll just use the whole segment text
                    # In a more sophisticated implementation, we'd extract just the sentence
                    
                    segment_bookmarks.append({
                        "keyword": keyword_text,
                        "category": keyword["category"],
                        "color": keyword["color"],
                        "start_time": segment["start"],
                        "end_time": segment["end"],
                        "text": text,
                        "char_start": start_pos,
                        "char_end": end_pos
                    })
            
            bookmarks.extend(segment_bookmarks)
        
        return {"bookmarks": bookmarks}
    
    def add_keyword(self, text: str, category: str, color: str) -> None:
        """Add a new keyword to the detector.
        
        Args:
            text: The keyword text to detect.
            category: The category of the keyword.
            color: The color to use for highlighting the keyword.
        """
        self.keywords.append({
            "text": text,
            "category": category,
            "color": color
        })
    
    def remove_keyword(self, text: str) -> bool:
        """Remove a keyword from the detector.
        
        Args:
            text: The keyword text to remove.
            
        Returns:
            True if the keyword was removed, False otherwise.
        """
        initial_length = len(self.keywords)
        self.keywords = [k for k in self.keywords if k["text"].lower() != text.lower()]
        return len(self.keywords) < initial_length
    
    def save_keywords(self, keywords_path: str) -> None:
        """Save keywords to a JSON file.
        
        Args:
            keywords_path: Path to the JSON file to save keywords to.
        """
        with open(keywords_path, "w") as f:
            json.dump(self.keywords, f, indent=2)
