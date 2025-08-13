"""Sentiment analysis module for the AudioLife application."""

import os
import json
import logging
import numpy as np
from typing import Dict, Any, List, Optional, Tuple
import time
import torch

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Try to import the transformer libraries
try:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    logger.warning("Transformers library not available, using mock implementation")
    TRANSFORMERS_AVAILABLE = False

class SentimentAnalyzer:
    """Sentiment analysis for transcribed audio segments."""

    def __init__(self, model_name: str = "distilbert-base-uncased-finetuned-sst-2-english"):
        """Initialize the sentiment analyzer.

        Args:
            model_name: The name of the sentiment analysis model to use.
        """
        self.model_name = model_name
        self.model = None
        self.tokenizer = None
        self.sentiment_pipeline = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"Using device: {self.device}")

    def load_model(self) -> None:
        """Load the sentiment analysis model."""
        if not TRANSFORMERS_AVAILABLE:
            logger.warning("Transformers library not available, using mock implementation")
            time.sleep(1)  # Simulate loading time
            logger.info("Mock sentiment model ready")
            return

        logger.info(f"Loading sentiment model {self.model_name}...")
        start_time = time.time()

        try:
            # Load the tokenizer and model
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModelForSequenceClassification.from_pretrained(self.model_name)

            # Move model to appropriate device
            self.model.to(self.device)

            # Create a sentiment analysis pipeline
            self.sentiment_pipeline = pipeline(
                "sentiment-analysis",
                model=self.model,
                tokenizer=self.tokenizer,
                device=0 if self.device == "cuda" else -1
            )

            load_time = time.time() - start_time
            logger.info(f"Sentiment model loaded successfully in {load_time:.2f} seconds")
        except Exception as e:
            logger.error(f"Failed to load sentiment model: {str(e)}")
            logger.warning("Falling back to mock implementation")

    def analyze_transcript(self, transcript: Dict[str, Any], window_seconds: int = 30) -> Dict[str, Any]:
        """Analyze sentiment in a transcript at regular intervals.

        Args:
            transcript: The transcript dictionary with segments.
            window_seconds: The time window in seconds for each sentiment analysis.

        Returns:
            A dictionary with sentiment scores for each time window.
        """
        if self.model is None and TRANSFORMERS_AVAILABLE:
            self.load_model()

        logger.info("Analyzing sentiment...")
        start_time = time.time()

        # Get the full duration of the audio
        if not transcript["segments"]:
            logger.warning("No transcript segments to analyze")
            return {"timeline": []}

        end_time = transcript["segments"][-1]["end"]

        # Create time windows
        windows = []
        for start_time_window in range(0, int(end_time) + window_seconds, window_seconds):
            end_window = min(start_time_window + window_seconds, end_time)

            # Find segments in this time window
            window_segments = []
            for segment in transcript["segments"]:
                if segment["start"] < end_window and segment["end"] > start_time_window:
                    window_segments.append(segment)

            # If we have segments in this window, analyze sentiment
            if window_segments:
                # Combine text from all segments in the window
                text = " ".join([segment["text"] for segment in window_segments])

                # Get sentiment score
                if TRANSFORMERS_AVAILABLE and self.sentiment_pipeline:
                    sentiment_score = self._analyze_sentiment(text)
                else:
                    # Fall back to rule-based approach if model not available
                    sentiment_score = self._rule_based_sentiment(text)

                windows.append({
                    "start": start_time_window,
                    "end": end_window,
                    "text": text,
                    "sentiment": sentiment_score
                })

        analysis_time = time.time() - start_time
        logger.info(f"Sentiment analysis completed in {analysis_time:.2f} seconds")

        return {"timeline": windows}

    def _analyze_sentiment(self, text: str) -> float:
        """Analyze sentiment using the transformer model.

        Args:
            text: The text to analyze.

        Returns:
            A sentiment score between -1 and 1.
        """
        try:
            # Handle empty text or very short text
            if not text or len(text) < 3:
                return 0.0

            # Truncate text if it's too long (transformers typically have a max length)
            if len(text) > 512:
                text = text[:512]

            # Get sentiment prediction
            result = self.sentiment_pipeline(text)

            # Map the result to our scale (-1 to 1)
            if result[0]["label"] == "POSITIVE":
                # Map confidence (0-1) to 0-1 scale
                score = result[0]["score"]
            else:
                # Map negative confidence (0-1) to -1-0 scale
                score = -result[0]["score"]

            return score

        except Exception as e:
            logger.error(f"Error analyzing sentiment: {str(e)}")
            # Fall back to rule-based approach
            return self._rule_based_sentiment(text)

    def _rule_based_sentiment(self, text: str) -> float:
        """Generate a sentiment score using rule-based approach as a fallback.

        Args:
            text: The text to analyze.

        Returns:
            A sentiment score between -1 and 1.
        """
        logger.debug("Using rule-based sentiment analysis as fallback")

        # Create more extensive sentiment lexicons
        positive_words = [
            "good", "great", "excellent", "wonderful", "happy", "pleased", "thanks",
            "love", "enjoy", "fantastic", "awesome", "brilliant", "amazing", "perfect",
            "appreciate", "excited", "best", "success", "achievement", "helpful",
            "positive", "advantage", "beneficial", "progress", "improvement"
        ]

        negative_words = [
            "bad", "terrible", "awful", "sad", "unhappy", "problem", "issue", "difficult",
            "hate", "dislike", "disappointing", "poor", "worse", "worst", "fail",
            "failure", "trouble", "difficult", "concern", "impossible", "annoying",
            "negative", "disadvantage", "harm", "worry", "anxiety", "stress"
        ]

        # Count sentiment words
        text_lower = text.lower()

        # Use more sophisticated word matching (check for word boundaries)
        positive_count = 0
        negative_count = 0

        # Split text into words
        words = text_lower.split()

        for word in words:
            # Strip punctuation
            word = word.strip(".,!?;:'\"()")

            if word in positive_words:
                positive_count += 1
            elif word in negative_words:
                negative_count += 1

        # Check for negation words that flip sentiment
        negation_words = ["not", "no", "never", "don't", "doesn't", "didn't", "isn't", "aren't", "wasn't", "weren't"]

        # Simple negation handling - check for negation words near sentiment words
        for i, word in enumerate(words):
            if word in negation_words and i + 1 < len(words):
                next_word = words[i + 1].strip(".,!?;:'\"()")
                if next_word in positive_words:
                    # Negated positive becomes negative
                    positive_count -= 1
                    negative_count += 1
                elif next_word in negative_words:
                    # Negated negative becomes positive
                    negative_count -= 1
                    positive_count += 1

        # Calculate a base score based on positive and negative words
        total_count = positive_count + negative_count
        if total_count > 0:
            base_score = (positive_count - negative_count) / total_count
        else:
            base_score = 0

        # Add a tiny bit of randomness to avoid uniform scores
        randomness = np.random.uniform(-0.1, 0.1) if total_count == 0 else 0

        # Combine and ensure the result is between -1 and 1
        score = max(-1.0, min(1.0, base_score + randomness))

        return score

    def render_sentiment_timeline(self, sentiment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate rendering data for the sentiment timeline.

        Args:
            sentiment_data: The sentiment analysis results.

        Returns:
            A dictionary with rendering information for the timeline.
        """
        if not sentiment_data["timeline"]:
            return {"error": "No sentiment data available"}

        # Prepare data for rendering
        timeline_data = []
        for window in sentiment_data["timeline"]:
            # Convert sentiment score to a color (red to green):
            # -1.0 (negative) -> RGB(255, 0, 0) -> #FF0000
            # 0.0 (neutral) -> RGB(255, 255, 0) -> #FFFF00
            # 1.0 (positive) -> RGB(0, 255, 0) -> #00FF00

            # Normalize sentiment value to range [0, 1] from [-1, 1]
            normalized_sentiment = (window["sentiment"] + 1) / 2

            # Calculate RGB values for a smoother gradient
            if normalized_sentiment < 0.5:
                # Red to Yellow gradient
                r = 255
                g = int(255 * 2 * normalized_sentiment)
                b = 0
            else:
                # Yellow to Green gradient
                r = int(255 * 2 * (1 - normalized_sentiment))
                g = 255
                b = 0

            # Convert to hex color
            color = f"#{r:02x}{g:02x}{b:02x}"

            # Add human-readable sentiment label
            if window["sentiment"] > 0.3:
                sentiment_label = "Positive"
            elif window["sentiment"] < -0.3:
                sentiment_label = "Negative"
            else:
                sentiment_label = "Neutral"

            timeline_data.append({
                "start": window["start"],
                "end": window["end"],
                "sentiment": window["sentiment"],
                "sentiment_label": sentiment_label,
                "color": color,
                "text": window["text"]
            })

        return {"timeline": timeline_data}
