# AudioLife - Advanced Features Documentation

This document describes the major features implemented in AudioLife, focusing on the real-world implementations that have replaced the previous mock systems.

## Table of Contents
1. [Audio File Upload](#audio-file-upload)
2. [Speech Transcription with Whisper](#speech-transcription-with-whisper)
3. [Speaker Diarization](#speaker-diarization)
4. [Sentiment Analysis](#sentiment-analysis)
5. [Microphone Monitoring](#microphone-monitoring)

## Audio File Upload

AudioLife now supports direct upload of audio files through a simple, intuitive interface.

### Supported Features
- Upload audio files directly through the UI
- Support for a wide range of audio formats:
  - **Standard formats**: WAV, MP3, OGG, FLAC
  - **Additional formats**: M4A, AAC, WMA, AIFF, ALAC, OPUS
- Automatic format conversion for maximum compatibility
- Accurate audio duration calculation
- Proper file handling with temporary storage
- Error handling for failed uploads
- Automatic processing after upload

### Usage
1. Navigate to the sidebar in the AudioLife app
2. Use the "Choose an audio file" uploader to select your audio file
3. The system will automatically process the file and add it to your recordings

## Speech Transcription with Whisper

The app now implements OpenAI's Whisper model for state-of-the-art speech transcription.

### Supported Features
- Multiple model sizes (tiny, base, small, medium, large) with adjustable accuracy vs. speed tradeoffs
- GPU acceleration when available
- Support for multiple languages
- Automatic segmentation with timestamps
- Fallback to mock data if model loading fails

### Usage
- Upload or record an audio file
- Transcription begins automatically
- Adjust the model size in settings to trade off between accuracy and speed
- View transcription results with accurate timestamps for each segment

### Technical Details
- Uses the latest version of OpenAI's Whisper
- Optimized for both CPU and GPU environments
- Configurable through the UI (Settings → Transcription)
- Provides accurate word-level transcription with timestamps

## Speaker Diarization

AudioLife implements real speaker diarization (identifying who is speaking when) using pyannote.audio.

### Supported Features
- Automatic identification of different speakers in audio
- Speaker embedding extraction for future identification
- Known speaker identification with confidence scores
- Integration with transcription for speaker-labeled transcripts
- User-friendly speaker labels (Speaker 1, Speaker 2, etc.)

### Usage
- Upload or record a conversation with multiple speakers
- The system automatically detects and labels different speakers
- Known speakers can be identified if their voice samples are stored
- Speaker sections are color-coded in the transcript

### Technical Details
- Uses the pyannote.audio diarization pipeline
- Requires HuggingFace authentication token for model access
- Robust fallback to mock implementation if dependencies are missing
- Supports speaker embedding extraction and storage for future speaker identification

## Sentiment Analysis

Real-time sentiment analysis has been implemented using transformer-based models.

### Supported Features
- Analysis of emotional tone throughout the conversation
- Timeline view with color-coded sentiment indicators
- Support for positive, negative, and neutral sentiment detection
- Enhanced rule-based fallback for when models aren't available
- Negation handling for more accurate sentiment detection

### Usage
- After transcription, sentiment analysis is performed automatically
- View the sentiment timeline to understand emotional patterns
- Hover over timeline segments to see the text and sentiment score
- Colors range from red (negative) to yellow (neutral) to green (positive)

### Technical Details
- Uses DistilBERT model fine-tuned for sentiment analysis
- Implements a sophisticated rule-based fallback system with:
  - Extended lexicons for positive/negative sentiment
  - Negation handling ("not good" is correctly identified as negative)
  - Contextual understanding for more accurate results
- Results are normalized to a -1 to 1 scale for consistent interpretation

## Microphone Monitoring

Real-time microphone monitoring has been implemented using PyAudio for accurate audio level detection.

### Supported Features
- Real-time audio level monitoring
- Automatic microphone detection and selection
- System tray integration on Windows
- Visual status indicators (active, idle, clipping)
- Weighted level averaging for smoother display
- Fallback to simulated data if hardware access fails

### Usage
- The microphone monitor starts automatically with the application
- Windows users see a system tray icon that changes color based on microphone status:
  - Green: Active (normal speech level)
  - Yellow: Idle (silence or very low volume)
  - Red: Clipping (volume too high)
- View detailed level information in the monitoring overlay

### Technical Details
- Implements PyAudio for direct hardware access
- Uses RMS (Root Mean Square) calculation for accurate audio levels
- Employs weighted averaging for smoother level display
- Provides robust error handling with graceful degradation
- System tray integration via pystray (Windows) with status coloring

## Environment Setup

To enable all features, ensure you have the following environment variables set:

```bash
# For HuggingFace models (speaker diarization)
export HF_TOKEN=your_huggingface_token
```

## Dependencies

The following key dependencies are required for these features:

```
# Core audio
pyaudio>=0.2.11
librosa>=0.9.1
pydub>=0.25.1

# AI and ML
torch>=1.10.0
transformers>=4.15.0
openai-whisper>=20230918
pyannote.audio>=2.1.1
huggingface-hub>=0.12.0

# UI and system integration
numpy>=1.21.0
scipy>=1.7.1
pillow>=9.0.0
pystray>=0.19.0
```

Run `pip install -r requirements.txt` to install all required dependencies.