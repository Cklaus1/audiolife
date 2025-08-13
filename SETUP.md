# AudioLife Setup Guide

This document provides detailed instructions for setting up AudioLife with all real-world features enabled.

## Prerequisites

- Python 3.8 or higher
- Windows/Linux/macOS operating system
- Administrator/sudo privileges for audio device access
- (Optional but recommended) HuggingFace account for speaker diarization model access

## Installation

1. Clone the repository or download the source code

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Set up environment variables (optional but recommended for full functionality):
   
   **For Windows:**
   ```powershell
   # PowerShell
   $env:HF_TOKEN = "your_huggingface_token"
   
   # CMD
   set HF_TOKEN=your_huggingface_token
   ```
   
   **For Linux/macOS:**
   ```bash
   export HF_TOKEN="your_huggingface_token"
   ```
   
   For permanent setup, add these to your environment configuration files.

## HuggingFace Token Setup (for Speaker Diarization)

To use the speaker diarization features with real models:

1. Create a HuggingFace account at https://huggingface.co/join
2. Generate an access token at https://huggingface.co/settings/tokens
3. Accept the model usage terms at https://huggingface.co/pyannote/speaker-diarization-3.1
4. Set your HF_TOKEN environment variable as shown above

## First Run

Launch the application:

```bash
python -m audiolife.main
```

On first run, the system will:
1. Create a configuration directory at `~/.audiolife`
2. Download AI models (may take a few minutes)
3. Initialize the application settings

## Configuration

All settings can be adjusted through the UI by clicking the "Settings" expander in the sidebar. Key settings include:

### Transcription Settings
- **Model**: Choose between different Whisper model sizes:
  - `tiny`: Fastest, least accurate
  - `base`: Good balance for quick transcription
  - `small`: Better accuracy, still reasonably fast
  - `medium`: (Default) Good accuracy for most purposes
  - `large`: Best accuracy, slower and more resource-intensive

### Speaker Recognition Settings
- **Enable speaker recognition**: Automatically identify known speakers
- **Minimum confidence**: Adjust the confidence threshold for speaker matching

### Integrations
- Evernote and Outlook Calendar integrations (requires authentication)

## Hardware Considerations

### Microphone
For best results, ensure your microphone is properly configured:
- Use a high-quality microphone when possible
- Ensure microphone permission is granted to Python/AudioLife
- Check system audio settings for proper input level

### Processing Power
Model performance depends on available hardware:
- **GPU**: Greatly improves performance for all AI features
- **Memory**: 4GB RAM minimum, 8GB+ recommended
- **Storage**: At least 2GB free space for models and recordings

### GPU Acceleration
If you have a compatible NVIDIA GPU:
1. Install CUDA and cuDNN according to your GPU model
2. The system will automatically detect and use GPU acceleration

## Troubleshooting

### Audio Input Issues
If microphone monitoring is not working:
- Check system permissions for microphone access
- Verify the correct input device is selected
- Try running with administrator/sudo privileges

### Model Loading Failures
If AI models fail to load:
- Check your internet connection (required for first download)
- Ensure sufficient disk space for model storage
- Verify your HuggingFace token is valid (for speaker diarization)

### Performance Issues
If the application is slow:
- Try a smaller Whisper model (base or small)
- Close other resource-intensive applications
- Ensure your system meets minimum requirements

## Resource Management

AudioLife downloads and caches models to avoid re-downloading. To manage disk space:

- Models are stored in the standard cache locations for each library:
  - Whisper: `~/.cache/whisper`
  - HuggingFace: `~/.cache/huggingface`
  
- To clear cached models:
  ```bash
  rm -rf ~/.cache/whisper
  rm -rf ~/.cache/huggingface
  ```

## Getting Help

If you encounter issues not addressed in this guide, please check:
- The project's issue tracker
- Log files located in `~/.audiolife/logs`