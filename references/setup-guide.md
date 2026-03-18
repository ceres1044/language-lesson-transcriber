# Setup Guide

## Prerequisites

| Requirement | Version | Check Command |
|---|---|---|
| Python | 3.10+ | `python3 --version` |
| FFmpeg | Any recent | `ffmpeg -version` |
| pip | Any | `pip --version` |

### Installing FFmpeg

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install ffmpeg
```

**Windows:**
Download from https://ffmpeg.org/download.html and add to PATH.

## API Keys

### OpenAI (Whisper Transcription)
1. Go to https://platform.openai.com/api-keys
2. Create a new key
3. Whisper API pricing: ~$0.006/minute of audio
4. A typical 85-minute lesson costs ~$0.50

### Anthropic (Claude Analysis)
1. Go to https://console.anthropic.com/
2. Create an API key
3. The skill uses Claude Sonnet 4 — costs ~$0.03-0.10 per analysis depending on transcript length

### Notion (Optional)
Only needed if you choose Notion as your output destination.
1. Go to https://www.notion.com/profile/integrations
2. Create a new integration
3. Give it read + write access
4. Connect it to your target database (Share > Invite > select your integration)

## Installation

```bash
# Clone or download the skill
cd language-lesson-transcriber

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# Install dependencies
pip install -r scripts/requirements.txt
```

## Quick Start

```bash
# 1. Run onboarding
python scripts/onboarding.py

# 2. Process your first recording
python scripts/main_processor.py path/to/your/recording.mp4

# 3. Check output (Notion, Markdown, or Anki depending on your config)
```

## Supported Languages

Whisper supports 50+ languages. Common ones:

| Language | Code | Quality |
|---|---|---|
| Korean | ko | Good |
| Japanese | ja | Good |
| Mandarin Chinese | zh | Good |
| Spanish | es | Excellent |
| French | fr | Excellent |
| German | de | Excellent |
| Italian | it | Good |
| Portuguese | pt | Good |
| Russian | ru | Good |
| Arabic | ar | Moderate |
| Hindi | hi | Moderate |
| Thai | th | Moderate |
| Vietnamese | vi | Moderate |

For languages with moderate Whisper quality, results improve significantly with clear audio (minimal background noise, close microphone).

## Cost Estimate Per Lesson

| Step | Service | Cost (85-min lesson) |
|---|---|---|
| Transcription | OpenAI Whisper | ~$0.50 |
| Analysis | Claude Sonnet 4 | ~$0.05 |
| Output | Notion/Markdown/Anki | Free |
| **Total** | | **~$0.55 per lesson** |
