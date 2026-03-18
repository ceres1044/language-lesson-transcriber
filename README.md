# Language Lesson Transcriber

Automatically convert language lesson recordings into structured study materials. Feed in a video or audio file from a tutoring session, and get organized vocabulary, phrases, grammar patterns, and teacher corrections sent to your preferred note-taking tool.

## Korean Study Notes

My Korean lesson notes on Notion for reference:
[Korean Study Notes](https://www.notion.so/2ffc304724b580a88a12ffda62f3de9f?v=2ffc304724b5815ea5c0000c07390854&source=copy_link)

## How It Works

1. **Extract audio** from video recordings (or accept audio directly)
2. **Transcribe** using OpenAI Whisper API
3. **Analyze** with an LLM (Claude, GPT-4, or any OpenAI-compatible API) to extract learning items
4. **Output** to Notion, Obsidian, Markdown, or Anki

## Features

- **Resumable pipeline** — interruptions don't waste API calls; re-run picks up where it left off
- **Smart deduplication** — prevents duplicate entries across sessions
- **Confidence filtering** — items tagged as High/Medium/Low based on how explicitly they were taught
- **Multi-output support** — Notion databases, Obsidian notes, Markdown files, or Anki flashcards
- **LLM agnostic** — works with Anthropic Claude, OpenAI, Groq, Ollama, and more
- **50+ languages** supported via Whisper
- **Auto-fetch mode** — monitor a folder and process new recordings automatically
- **Smart chunking** — long recordings split into manageable pieces for API limits

## Prerequisites

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/) installed and on your PATH
- An OpenAI API key (for Whisper transcription)
- An LLM API key (Anthropic, OpenAI, or compatible provider)

## Quick Start

```bash
# Clone the repo
git clone https://github.com/ceres1044/language-lesson-transcriber.git
cd language-lesson-transcriber

# Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r scripts/requirements.txt

# Run interactive setup (creates config.json and .env)
python scripts/onboarding.py

# Process your first recording
python scripts/main_processor.py path/to/recording.mp4
```

## Usage

```bash
# Process a video recording
python scripts/main_processor.py path/to/recording.mp4

# Process audio directly
python scripts/main_processor.py path/to/audio.mp3

# Skip sending to output (transcribe & analyze only)
python scripts/main_processor.py recording.mp4 --skip-output

# Reset and reprocess from scratch
python scripts/main_processor.py recording.mp4 --reset

# Reset from a specific step
python scripts/main_processor.py recording.mp4 --reset-from analysis_done

# Override session date
python scripts/main_processor.py recording.mp4 --session-date 2026-03-17
```

### Auto-Fetch (watch a folder for new recordings)

```bash
python scripts/auto_fetch.py                      # Run once
python scripts/auto_fetch.py --install-scheduler   # Set up recurring schedule
```

## Output Formats

| Format | Description |
|--------|-------------|
| **Notion** | Structured database with filtered views (To Review, By Type, By Session, etc.) |
| **Obsidian** | Individual notes with YAML frontmatter, tags, and wikilinks |
| **Markdown** | One `.md` file per session with organized tables |
| **Anki** | CSV import-ready for spaced repetition flashcards |

## Cost

Approximately **$0.55 per 85-minute lesson** (~$0.50 Whisper + ~$0.05 LLM analysis).

## Project Structure

```
language-lesson-transcriber/
├── scripts/
│   ├── main_processor.py        # Main pipeline orchestrator
│   ├── onboarding.py            # Interactive setup wizard
│   ├── claude_analyzer.py       # LLM analysis (model-agnostic)
│   ├── output_sender.py         # Multi-output adapter
│   ├── state_manager.py         # Progress tracking & resume
│   ├── auto_fetch.py            # Folder monitoring & scheduler
│   ├── rename_recordings.py     # File rename utility
│   └── requirements.txt         # Python dependencies
├── assets/
│   ├── config.template.json     # Config template
│   └── .env.template            # Environment variable template
├── references/
│   ├── setup-guide.md           # Installation & cost guide
│   ├── notion-setup.md          # Notion database setup
│   └── recording-rename-guide.md
└── output/                      # Generated at runtime
```


## License

[MIT](LICENSE)
