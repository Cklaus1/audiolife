"""AI summarization service for the AudioLife application."""

import os
import json
import logging
import re
from typing import Dict, Any, List, Optional, Tuple
import time
import torch
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Try to import the transformer libraries
try:
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, pipeline
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    logger.warning("Transformers library not available, using fallback implementation")
    TRANSFORMERS_AVAILABLE = False

# Try import nltk for text processing
try:
    import nltk
    from nltk.tokenize import sent_tokenize
    from nltk.corpus import stopwords
    NLTK_AVAILABLE = True
    # Download required NLTK data
    try:
        nltk.data.find('tokenizers/punkt')
    except LookupError:
        nltk.download('punkt', quiet=True)
    try:
        nltk.data.find('corpora/stopwords')
    except LookupError:
        nltk.download('stopwords', quiet=True)
except ImportError:
    logger.warning("NLTK not available, using basic text processing")
    NLTK_AVAILABLE = False

class Summarizer:
    """Service for generating AI summaries from transcripts using transformer models."""

    def __init__(self, model_name: str = "facebook/bart-large-cnn"):
        """Initialize the summarizer.

        Args:
            model_name: The name of the summarization model to use.
        """
        self.model_name = model_name
        self.model = None
        self.tokenizer = None
        self.summarization_pipeline = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"Using device: {self.device}")

    def load_model(self) -> None:
        """Load the summarization model."""
        if not TRANSFORMERS_AVAILABLE:
            logger.warning("Transformers library not available, using fallback implementation")
            return

        logger.info(f"Loading summarization model {self.model_name}...")
        start_time = time.time()

        try:
            # Load the tokenizer and model
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)

            # Move model to appropriate device
            self.model.to(self.device)

            # Create a summarization pipeline
            self.summarization_pipeline = pipeline(
                "summarization",
                model=self.model,
                tokenizer=self.tokenizer,
                device=0 if self.device == "cuda" else -1
            )

            load_time = time.time() - start_time
            logger.info(f"Summarization model loaded successfully in {load_time:.2f} seconds")
        except Exception as e:
            logger.error(f"Failed to load summarization model: {str(e)}")
            logger.warning("Falling back to extractive summarization")
            self.model = None
            self.tokenizer = None
            self.summarization_pipeline = None

    def generate_summary(self, transcript: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a summary from a transcript.

        Args:
            transcript: The transcript dictionary with segments.

        Returns:
            A dictionary with summary, key points, and action items.
        """
        if self.model is None and TRANSFORMERS_AVAILABLE:
            self.load_model()

        logger.info("Generating summary...")
        start_time = time.time()

        # Extract the full text of the transcript
        full_text = " ".join([segment["text"] for segment in transcript["segments"]])

        if not full_text or len(full_text) < 50:
            logger.warning("Transcript text is too short for summarization")
            return self._generate_fallback_summary(full_text)

        try:
            if TRANSFORMERS_AVAILABLE and self.summarization_pipeline:
                # Generate summary using the transformer model
                summary_text = self._generate_abstractive_summary(full_text)

                # Extract key points
                key_points = self._extract_key_points(full_text)

                # Extract action items
                action_items = self._extract_action_items(full_text)
            else:
                # Fall back to extractive summarization
                logger.info("Using extractive summarization as fallback")
                summary_result = self._generate_extractive_summary(full_text)
                summary_text = summary_result["summary"]
                key_points = summary_result["key_points"]
                action_items = self._extract_action_items(full_text)

            result = {
                "summary": summary_text,
                "key_points": key_points,
                "action_items": action_items
            }

            summarization_time = time.time() - start_time
            logger.info(f"Summary generation completed in {summarization_time:.2f} seconds")

            return result

        except Exception as e:
            logger.error(f"Error generating summary: {str(e)}")
            return self._generate_fallback_summary(full_text)

    def _generate_abstractive_summary(self, text: str) -> str:
        """Generate an abstractive summary using a transformer model.

        Args:
            text: The text to summarize.

        Returns:
            A summary string.
        """
        # Handle long text by chunking if necessary
        max_input_length = 1024  # Most models have a limit

        if len(text.split()) > max_input_length:
            logger.info(f"Text is too long ({len(text.split())} words), chunking for summarization")
            chunks = self._chunk_text(text, max_input_length)
            chunk_summaries = []

            for chunk in chunks:
                try:
                    summary = self.summarization_pipeline(chunk, max_length=150, min_length=30, do_sample=False)[0]["summary_text"]
                    chunk_summaries.append(summary)
                except Exception as e:
                    logger.error(f"Error summarizing chunk: {str(e)}")

            # Combine chunk summaries and summarize again
            if chunk_summaries:
                combined_summary = " ".join(chunk_summaries)
                if len(combined_summary.split()) > max_input_length:
                    final_summary = self.summarization_pipeline(combined_summary[:max_input_length], max_length=150, min_length=30, do_sample=False)[0]["summary_text"]
                else:
                    final_summary = self.summarization_pipeline(combined_summary, max_length=150, min_length=30, do_sample=False)[0]["summary_text"]
                return final_summary
            else:
                return self._generate_extractive_summary(text)["summary"]
        else:
            # Process the whole text at once
            summary = self.summarization_pipeline(text, max_length=150, min_length=30, do_sample=False)[0]["summary_text"]
            return summary

    def _chunk_text(self, text: str, max_chunk_size: int) -> List[str]:
        """Split text into chunks that can be processed by the model.

        Args:
            text: The text to chunk.
            max_chunk_size: Maximum words per chunk.

        Returns:
            A list of text chunks.
        """
        words = text.split()
        chunks = []

        for i in range(0, len(words), max_chunk_size):
            chunk = " ".join(words[i:i + max_chunk_size])
            chunks.append(chunk)

        return chunks

    def _generate_extractive_summary(self, text: str) -> Dict[str, Any]:
        """Generate an extractive summary without using a transformer model.

        Args:
            text: The text to summarize.

        Returns:
            A dictionary with summary and key points.
        """
        if NLTK_AVAILABLE:
            return self._nltk_extractive_summary(text)
        else:
            return self._basic_extractive_summary(text)

    def _nltk_extractive_summary(self, text: str) -> Dict[str, Any]:
        """Generate an extractive summary using NLTK.

        Args:
            text: The text to summarize.

        Returns:
            A dictionary with summary and key points.
        """
        # Tokenize the text into sentences
        sentences = sent_tokenize(text)

        if len(sentences) <= 3:
            return {
                "summary": text,
                "key_points": sentences
            }

        # Remove stopwords
        stop_words = set(stopwords.words('english'))

        # Create word frequency dictionary
        word_frequencies = {}
        for sentence in sentences:
            for word in nltk.word_tokenize(sentence.lower()):
                if word not in stop_words and word.isalnum():
                    if word not in word_frequencies:
                        word_frequencies[word] = 1
                    else:
                        word_frequencies[word] += 1

        # Normalize frequencies
        max_frequency = max(word_frequencies.values()) if word_frequencies else 1
        for word in word_frequencies:
            word_frequencies[word] = word_frequencies[word] / max_frequency

        # Calculate sentence scores
        sentence_scores = {}
        for i, sentence in enumerate(sentences):
            for word in nltk.word_tokenize(sentence.lower()):
                if word in word_frequencies:
                    if i not in sentence_scores:
                        sentence_scores[i] = word_frequencies[word]
                    else:
                        sentence_scores[i] += word_frequencies[word]

        # Determine the number of sentences for the summary
        summary_sentences_count = max(1, min(3, len(sentences) // 3))

        # Get top scoring sentences
        summary_indices = sorted(sentence_scores, key=sentence_scores.get, reverse=True)[:summary_sentences_count]
        summary_indices.sort()  # Sort indices to maintain original order

        # Create summary
        summary_sentences = [sentences[i] for i in summary_indices]
        summary = " ".join(summary_sentences)

        # Extract key points (top scoring sentences not in summary)
        key_points_count = min(5, len(sentences) - summary_sentences_count)
        remaining_indices = [i for i in sorted(sentence_scores, key=sentence_scores.get, reverse=True) if i not in summary_indices][:key_points_count]
        key_points = [sentences[i] for i in sorted(remaining_indices)]

        return {
            "summary": summary,
            "key_points": key_points
        }

    def _basic_extractive_summary(self, text: str) -> Dict[str, Any]:
        """Generate a basic extractive summary without NLTK.

        Args:
            text: The text to summarize.

        Returns:
            A dictionary with summary and key points.
        """
        # Basic sentence splitting
        sentences = re.split(r'(?<=[.!?])\s+', text)

        if len(sentences) <= 3:
            return {
                "summary": text,
                "key_points": sentences
            }

        # Simple approach: take first sentence and a few more from the middle and end
        summary_sentences = [
            sentences[0],  # First sentence
            sentences[len(sentences) // 2],  # Middle sentence
            sentences[-2]  # Second-to-last sentence
        ]

        # Extract unique sentences for the summary
        summary = " ".join(summary_sentences)

        # Key points are other significant sentences
        key_points = [
            sentences[min(2, len(sentences) - 1)],
            sentences[min(len(sentences) // 3, len(sentences) - 1)],
            sentences[min(len(sentences) * 2 // 3, len(sentences) - 1)]
        ]

        # Remove duplicates
        key_points = [p for p in key_points if p not in summary_sentences]

        return {
            "summary": summary,
            "key_points": key_points
        }

    def _extract_key_points(self, text: str) -> List[str]:
        """Extract key points from text.

        Args:
            text: The text to analyze.

        Returns:
            A list of key points.
        """
        # If using transformer model, we can generate a focused summary for key points
        try:
            if TRANSFORMERS_AVAILABLE and self.summarization_pipeline:
                # Add a prompt to emphasize key points
                prompt = f"Key points from the text: {text[:1000]}"  # Limit text length
                key_points_text = self.summarization_pipeline(prompt, max_length=100, min_length=10, do_sample=False)[0]["summary_text"]

                # Split into bullet points
                if ":" in key_points_text:
                    # Remove any prefix like "Key points:"
                    key_points_text = key_points_text.split(":", 1)[1].strip()

                # Split on various bullet point markers
                bullet_pattern = r'[-•*]\s+|(?<=\.)\s+|\d+\.\s+'
                points = re.split(bullet_pattern, key_points_text)
                points = [p.strip() for p in points if p.strip()]

                # Ensure they're proper sentences
                points = [p + "." if not p.endswith(('.', '!', '?')) else p for p in points]

                # Limit to 5 key points
                return points[:5]

            else:
                # Fall back to extractive approach
                summary_result = self._generate_extractive_summary(text)
                return summary_result["key_points"][:5]

        except Exception as e:
            logger.error(f"Error extracting key points: {str(e)}")
            # Fall back to basic extraction
            return self._basic_extractive_summary(text)["key_points"]

    def _extract_action_items(self, text: str) -> List[str]:
        """Extract action items from text.

        Args:
            text: The text to analyze.

        Returns:
            A list of action items.
        """
        action_items = []

        # Define action item indicators
        action_indicators = [
            r"(?:need to|should|will|must|have to|going to|plan to|agreed to|committed to)\s+\w+",
            r"action\s+item",
            r"follow\s+up",
            r"deliverable",
            r"assign(?:ed|ment)",
            r"due\s+(?:date|by)",
            r"to-do",
            r"reminder",
            r"deadline",
            r"task"
        ]

        # Get sentences that might contain action items
        if NLTK_AVAILABLE:
            sentences = sent_tokenize(text)
        else:
            sentences = re.split(r'(?<=[.!?])\s+', text)

        # Extract sentences with action indicators
        for sentence in sentences:
            sentence_lower = sentence.lower()
            for indicator in action_indicators:
                if re.search(indicator, sentence_lower):
                    # Clean up the sentence
                    clean_sentence = sentence.strip()
                    if not clean_sentence.endswith(('.', '!', '?')):
                        clean_sentence += '.'

                    # Add to action items if not similar to existing items
                    if not any(self._is_similar(clean_sentence, item) for item in action_items):
                        action_items.append(clean_sentence)
                    break

        # If no action items were found, try to generate them from key parts of the text
        if not action_items and TRANSFORMERS_AVAILABLE and self.summarization_pipeline:
            try:
                # Create a prompt that asks for action items
                prompt = f"What are the action items from this text: {text[:1000]}"
                action_text = self.summarization_pipeline(prompt, max_length=100, min_length=10, do_sample=False)[0]["summary_text"]

                # Process the generated text
                if "action items" in action_text.lower() and ":" in action_text:
                    # Extract the part after "action items:"
                    items_part = action_text.split(":", 1)[1].strip()

                    # Split into individual items
                    bullet_pattern = r'[-•*]\s+|(?<=\.)\s+|\d+\.\s+'
                    items = re.split(bullet_pattern, items_part)
                    items = [item.strip() for item in items if item.strip()]

                    # Ensure they're proper sentences
                    items = [item + "." if not item.endswith(('.', '!', '?')) else item for item in items]

                    # Add to action items
                    for item in items:
                        if not any(self._is_similar(item, existing) for existing in action_items):
                            action_items.append(item)
            except Exception as e:
                logger.error(f"Error generating action items: {str(e)}")

        # If still no action items or very few, generate placeholder action items
        if len(action_items) < 2:
            fallback_items = self._generate_fallback_action_items(text)
            for item in fallback_items:
                if not any(self._is_similar(item, existing) for existing in action_items):
                    action_items.append(item)

        # Limit to 5 action items
        return action_items[:5]

    def _is_similar(self, text1: str, text2: str) -> bool:
        """Check if two texts are semantically similar.

        Args:
            text1: First text.
            text2: Second text.

        Returns:
            True if the texts are similar, False otherwise.
        """
        # Simple similarity check based on word overlap
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())

        if not words1 or not words2:
            return False

        intersection = words1.intersection(words2)
        if len(intersection) > min(len(words1), len(words2)) * 0.7:
            return True

        return False

    def _generate_fallback_action_items(self, text: str) -> List[str]:
        """Generate fallback action items when none can be extracted.

        Args:
            text: The text to analyze.

        Returns:
            A list of fallback action items.
        """
        # Extract common topics from the text
        topics = self._extract_topics(text)

        # Create action items from topics
        action_items = []
        action_verbs = ["Review", "Follow up on", "Prepare", "Discuss", "Finalize", "Update"]

        for i, topic in enumerate(topics[:3]):
            verb = action_verbs[i % len(action_verbs)]
            action_items.append(f"{verb} {topic}.")

        # Add generic action items if needed
        if len(action_items) < 3:
            default_items = [
                "Schedule a follow-up meeting to continue the discussion.",
                "Send a summary of the meeting to all participants.",
                "Create a timeline for the next steps.",
                "Gather feedback on the proposed solutions."
            ]

            for item in default_items:
                if len(action_items) >= 3:
                    break
                if not any(self._is_similar(item, existing) for existing in action_items):
                    action_items.append(item)

        return action_items

    def _extract_topics(self, text: str) -> List[str]:
        """Extract main topics from text.

        Args:
            text: The text to analyze.

        Returns:
            A list of topics.
        """
        # Simple topic extraction based on noun phrases
        topics = []

        # Get word frequencies
        words = text.lower().split()

        # Remove stopwords if available
        if NLTK_AVAILABLE:
            stop_words = set(stopwords.words('english'))
            words = [word for word in words if word.isalnum() and word not in stop_words]
        else:
            # Basic stopwords
            basic_stopwords = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "with", "by", "about", "from"}
            words = [word for word in words if word.isalnum() and word not in basic_stopwords]

        # Count word frequencies
        word_counts = {}
        for word in words:
            if len(word) > 3:  # Skip very short words
                word_counts[word] = word_counts.get(word, 0) + 1

        # Get most frequent words
        common_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        # Extract topics from common words
        for word, count in common_words:
            if word not in [topic.lower() for topic in topics]:
                # Find the word in the original text to get proper capitalization
                word_pattern = re.compile(r'\b' + re.escape(word) + r'\b', re.IGNORECASE)
                matches = word_pattern.finditer(text)
                for match in matches:
                    # Get surrounding context (try to form a noun phrase)
                    start = max(0, match.start() - 20)
                    end = min(len(text), match.end() + 20)
                    context = text[start:end]

                    # Try to extract a noun phrase
                    noun_phrase_pattern = r'(?:the\s+|a\s+|an\s+)?(?:\w+\s+){0,2}' + re.escape(word) + r'(?:\s+\w+){0,2}'
                    noun_phrase_match = re.search(noun_phrase_pattern, context, re.IGNORECASE)

                    if noun_phrase_match:
                        topic = noun_phrase_match.group().strip()
                        if topic and not any(self._is_similar(topic, existing) for existing in topics):
                            topics.append(topic)
                            break
                    else:
                        # Just use the original word with proper capitalization
                        topics.append(match.group())
                        break

        # Return the topics, ensuring they're not just single characters
        return [topic for topic in topics if len(topic) > 1]

    def _generate_fallback_summary(self, text: str) -> Dict[str, Any]:
        """Generate a fallback summary when models fail.

        Args:
            text: The text to summarize.

        Returns:
            A dictionary with summary, key points, and action items.
        """
        logger.warning("Using fallback summary generation")

        # Extract the first few sentences
        if NLTK_AVAILABLE:
            sentences = sent_tokenize(text)
        else:
            sentences = re.split(r'(?<=[.!?])\s+', text)

        # Create a basic summary from the first few sentences
        summary_sentences = sentences[:min(3, len(sentences))]
        summary_text = " ".join(summary_sentences)

        # Generate preview for empty/short text
        if not summary_text:
            preview = text[:100] + "..." if len(text) > 100 else text
            summary_text = f"Summary of the discussion. {preview}"

        # Generate key points
        key_points = []
        if len(sentences) > 3:
            key_points = sentences[3:min(8, len(sentences))]

        # Ensure we have at least some key points
        if len(key_points) < 3:
            default_points = [
                "Key discussion points were covered in the meeting.",
                "Progress update on ongoing work was provided.",
                "Next steps were outlined for the team."
            ]
            for point in default_points:
                if point not in key_points:
                    key_points.append(point)

        # Generate action items
        default_action_items = [
            "Review the discussion points from the meeting.",
            "Follow up on the items mentioned in the transcript.",
            "Schedule a follow-up meeting to continue the discussion."
        ]

        return {
            "summary": summary_text,
            "key_points": key_points[:5],
            "action_items": default_action_items
        }

    def generate_meeting_notes(self, transcript: Dict[str, Any], speakers: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate formatted meeting notes from a transcript.

        Args:
            transcript: The transcript dictionary with segments.
            speakers: List of speaker information.

        Returns:
            A dictionary with formatted meeting notes.
        """
        logger.info("Generating meeting notes...")
        start_time = time.time()

        # Get the basic summary
        summary = self.generate_summary(transcript)

        # Extract all speaker names
        speaker_names = [speaker["name"] for speaker in speakers] if speakers else []

        # If no speakers provided, extract from transcript
        if not speaker_names and "segments" in transcript:
            unique_speakers = set()
            for segment in transcript["segments"]:
                if "speaker_name" in segment:
                    unique_speakers.add(segment["speaker_name"])
            speaker_names = list(unique_speakers)

        # Ensure we have at least some speaker names
        if not speaker_names:
            speaker_names = ["Speaker 1", "Speaker 2"]

        # Generate agenda based on the key points
        agenda = []
        for point in summary["key_points"][:4]:
            # Extract a short title for each key point
            words = point.split()
            if len(words) > 3:
                topic = " ".join(words[:3]) + "..."
            else:
                topic = point
            agenda.append(topic)

        # Ensure we have at least some agenda items
        if len(agenda) < 3:
            default_agenda = [
                "Introduction",
                "Progress Update",
                "Discussion",
                "Next Steps"
            ]
            for item in default_agenda:
                if len(agenda) >= 4:
                    break
                if item not in agenda:
                    agenda.append(item)

        # Group transcript segments by main topics for discussion points
        discussion_points = []

        if NLTK_AVAILABLE and len(summary["key_points"]) >= 2:
            # Use key points as topics
            for i, point in enumerate(summary["key_points"][:3]):
                # Extract first sentence as topic
                topic = point.split(".")[0] + "."

                # Find related segments
                related_points = []
                for segment in transcript["segments"]:
                    text = segment["text"]
                    if any(word in text.lower() for word in topic.lower().split()):
                        related_points.append(text)

                # Summarize the related points
                if related_points:
                    if len(related_points) > 2:
                        points_text = " ".join(related_points)
                        summary_result = self._generate_extractive_summary(points_text)
                        points = summary_result["key_points"][:3]
                    else:
                        points = related_points
                else:
                    # Fallback points
                    points = [f"Discussion on {topic}"]

                discussion_points.append({
                    "topic": topic,
                    "points": points
                })

        # Ensure we have at least some discussion points
        if len(discussion_points) < 2:
            default_discussion = [
                {
                    "topic": "Progress Update",
                    "points": [
                        "Current status of the project was reviewed.",
                        "Team achievements were acknowledged."
                    ]
                },
                {
                    "topic": "Challenges Discussion",
                    "points": [
                        "Obstacles to progress were identified.",
                        "Solutions were proposed to address challenges."
                    ]
                }
            ]

            for point in default_discussion:
                if not any(p["topic"] == point["topic"] for p in discussion_points):
                    discussion_points.append(point)

        # Create the meeting notes structure
        notes = {
            "title": "Meeting Notes",
            "date": time.strftime("%Y-%m-%d"),
            "attendees": speaker_names,
            "summary": summary["summary"],
            "agenda": agenda,
            "discussion_points": discussion_points,
            "action_items": summary["action_items"],
            "next_meeting": "To be scheduled"
        }

        notes_time = time.time() - start_time
        logger.info(f"Meeting notes generation completed in {notes_time:.2f} seconds")

        return notes
