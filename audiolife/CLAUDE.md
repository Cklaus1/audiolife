# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Application

- **Start the application**: `streamlit run main.py`
- **Entry point**: `main.py` - initializes all services and starts the Streamlit UI

## Development Commands

This is a Python project using Streamlit. No package.json, requirements.txt, or build system was found in the codebase.

## Architecture Overview

AudioLife is a comprehensive audio processing application built with Streamlit that provides recording, transcription, analysis, and integration capabilities.

### Core Components

- **Main Application**: `main.py` - Entry point that initializes services and runs the Streamlit app
- **UI Layer**: `ui/` - Streamlit-based interface with modular components
  - `app.py` - Main application class
  - `sidebar.py` - Recording controls and navigation
  - `main_view.py` - Primary content display
- **Services**: `services/` - Core business logic
  - `config.py` - Configuration management with JSON file storage
  - `recording.py` - Audio recording and import (supports WAV, MP3, M4A, etc.)
  - `pipeline.py` - Multi-stage audio processing orchestration
  - `export.py` - Data export functionality
  - `integrations.py` - Third-party service integrations
  - `summarizer.py` - Text summarization

### Processing Pipeline

The `ProcessingPipeline` class orchestrates a 7-stage process:
1. **Transcription** - Audio to text conversion
2. **Diarization** - Speaker identification and separation  
3. **Sentiment Analysis** - Emotional tone analysis with timeline
4. **Keyword Detection** - Configurable keyword/phrase detection
5. **Speaker Analytics** - Speaking time and participation metrics
6. **Summarization** - Key points and action items extraction
7. **Rule Evaluation** - Custom rule-based automation

### Analysis Modules

- `analysis/` - Specialized analysis components
  - `keywords.py` - Keyword detection and bookmarking
  - `sentiment.py` - Sentiment analysis with timeline visualization
  - `speaker_analytics.py` - Speaker participation metrics
- `transcription/` - Audio processing
  - `transcriber.py` - Speech-to-text conversion
  - `diarizer.py` - Speaker identification and timeline creation
- `utils/` - Supporting utilities
  - `mic_monitor.py` - System tray integration
  - `voice_commands.py` - Hotkey management
  - `rules.py` - Custom rule engine

### Configuration System

Configuration is managed through JSON files stored in `~/.audiolife/`:
- `settings.json` - Application settings (transcription, integrations, UI preferences)
- `speakers.json` - Known speaker profiles for diarization
- `recordings.json` - Recording metadata and history
- `keywords.json` - Custom keywords for detection

The application creates these files with sensible defaults on first run.

### Key Patterns

- **Async Processing**: Audio processing runs in background threads with callback-based progress updates
- **Service Injection**: Main components accept service instances for testability
- **Caching**: Processing results are cached by recording ID for performance
- **Modular UI**: Streamlit components are separated into logical modules
- **Configuration-Driven**: Keywords, speakers, and settings are externally configurable