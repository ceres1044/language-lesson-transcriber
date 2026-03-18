---
name: language-lesson-transcriber
description: Turns language lesson recordings (video/audio) into structured study notes — vocabulary, phrases, grammar, and teacher corrections — with automatic transcription and LLM analysis. Use when user says "transcribe my lesson", "process my language class recording", "extract vocabulary from my tutoring session", "turn my lesson video into study notes", "set up lesson processing", or mentions processing recordings of language classes/tutoring sessions. Supports any non-English target language. Model-agnostic (Claude, GPT, Groq, Ollama). Outputs to Notion, Obsidian, Markdown, or Anki CSV.
license: MIT
allowed-tools: "Bash(python:*) Bash(ffmpeg:*) Bash(ffprobe:*) Bash(pip:*) Bash(mkdir:*) Bash(ls:*) Bash(cat:*) Read Write Edit WebFetch"
metadata:
  author: Jing Chen
  version: 2.0.0
  category: language-learning
  tags: [transcription, language-learning, whisper, notion, obsidian, anki, vocabulary, study-notes]
---

# Language Lesson Transcriber

Automatically turn language lesson recordings into structured study notes with vocabulary, phrases, grammar patterns, and teacher corrections — for ANY non-English target language.

## What This Skill Does

Takes a video or audio recording of a language lesson (e.g., Korean tutoring on Google Meet, Spanish class on Zoom) and produces organized study materials through this pipeline:

1. **Extract audio** from video (skip if input is already audio)
2. **Chunk audio** into pieces under 25MB for Whisper API
3. **Transcribe** via OpenAI Whisper (cloud, not local — no CPU drain)
4. **Analyze** with any LLM (Claude, GPT, Groq, Ollama, etc.) to extract vocabulary, phrases, grammar, corrections
5. **Send** to user's chosen output (Notion, Obsidian, Markdown, or Anki CSV)
6. **Clean up** intermediate files based on user preferences

Key features:
- Resumable pipeline — if interrupted, picks up where it left off
- Smart deduplication — never creates duplicate entries in output
- Progress visualization — clear terminal output showing current step and errors
- Skip detection — never re-transcribes, re-analyzes, or re-sends already-done work
- Date labeling — extracts lesson date from filename for organizing notes chronologically
- Auto-fetch — optionally watches a folder for new recordings and processes automatically
- File cleanup — removes intermediate files (audio chunks, full audio) after completion, keeps transcripts and analysis JSON for future reference

## Critical: Onboarding First

Before running any processing, you MUST complete the onboarding flow. The user needs a `config.json` in the project directory. Run the onboarding by executing:

```bash
python scripts/onboarding.py
```

Or guide the user through these questions manually and create the config:

### Required Information from User

#### 1. Target Language
- What language are you learning? (e.g., Korean, Japanese, Spanish, Mandarin, French)
- This sets the Whisper `language` parameter and Claude analysis prompt language

#### 2. Class Participants
- Teacher's name (used in Claude prompt to identify who is teaching)
- Student's name (used to identify who is learning and making mistakes)

#### 3. Input Source
- **Recording format**: Video (mp4, mov, m4v, webm) or Audio (mp3, wav, m4a, ogg)?
- **Where are recordings saved?** Examples:
  - Google Drive folder (synced locally via Google Drive for Desktop)
  - Local Downloads folder
  - Zoom recordings folder
  - A custom path
- **Filename pattern**: How are files named? The skill needs to extract the lesson date.
  - `Korean_Class_MM_DD_YYYY.mp4` (Google Meet renamed via Apps Script)
  - `GMT20260317-140000_Recording.mp4` (Zoom default)
  - `2026-03-17_lesson.mp3` (custom)
  - Other — ask user to describe, then write a parser

#### 4. Analysis LLM
The analysis step is model-agnostic. Ask the user which LLM to use:
- **Anthropic** (Claude) — recommended, best quality for language extraction
- **OpenAI** (GPT-4o) — good alternative, shares API key with Whisper
- **OpenAI-compatible** — any provider with an OpenAI-compatible API:
  - Groq (fast, free tier), Together AI, Fireworks
  - Local: Ollama, LM Studio, vLLM (no API key needed, set base_url)

Config fields: `analysis.provider`, `analysis.model`, `analysis.base_url` (if compatible), `analysis.api_key_env`

#### 5. Analysis Prompt Customization
The prompt controls what the LLM extracts. A default prompt is provided that extracts vocabulary, phrases, grammar, and teacher corrections with 2 example sentences each and confidence scoring. During onboarding, the user can:
- **Use default as-is** — good starting point
- **Review and edit** — the default is saved to `prompt_template.md` for editing
- **Write from scratch** — for users with specific needs

The prompt is a Markdown template with these variables: `{target_language}`, `{teacher_name}`, `{student_name}`, `{session_date}`, `{transcript}`. It must instruct the LLM to return JSON with a `learning_materials` array where each item has at least `target_text`, `english`, `type`, and `confidence`.

Common customizations users may want:
- Add extraction categories (cultural notes, pronunciation tips, formality levels)
- Change example sentence count
- Add native language translations alongside English
- Focus on specific skills (conversation vs reading vs writing)
- Add difficulty level tagging (beginner/intermediate/advanced)

#### 6. Output Destination
- **Notion** (recommended for structured review):
  - Notion API token (from https://www.notion.com/profile/integrations)
  - Database ID (from the database URL)
  - The skill will create the database schema if needed
- **Obsidian** (for PKM / knowledge graph users):
  - Path to Obsidian vault
  - Creates individual notes with YAML frontmatter, tags, and wikilinks
  - Organized into folders: Vocabulary/, Phrases/, Grammar/, Corrections/
  - Session index note with links to all items from that lesson
  - File-based deduplication (skips if note already exists)
- **Markdown files** (simple, no API needed):
  - Output directory path
  - One `.md` file per session with tables for vocab/phrases/grammar
- **Anki CSV** (for spaced repetition):
  - Output directory path
  - Generates import-ready CSV with front/back cards

Note: The workflow produces structured item data (JSON). Any tool that can consume structured data works. The four outputs above cover: database (Notion), knowledge management (Obsidian), flat files (Markdown), and spaced repetition (Anki). Users wanting Google Sheets, Quizlet, or other tools can use the analysis JSON directly or request a new output adapter.

#### 7. API Keys
- **OpenAI API key** (always needed for Whisper transcription) — from https://platform.openai.com/api-keys
- **Analysis LLM key** (depends on provider chosen in step 4):
  - Anthropic: `ANTHROPIC_API_KEY` from https://console.anthropic.com/
  - OpenAI: uses the same `OPENAI_API_KEY` (no extra key)
  - Compatible: whatever env var the user configures (default `LLM_API_KEY`)
  - Local (Ollama/LM Studio): no key needed
- Notion token (if using Notion output)

#### 6. Cleanup Preferences
After the workflow completes, which files should be kept vs removed?
- **Recommended (default)**:
  - REMOVE: full extracted audio, audio chunks (processing artifacts)
  - KEEP: transcript JSON (for re-analysis), analysis JSON (for re-sending)
  - KEEP: original recording (never touched by the skill)
- **Keep everything**: Don't delete any intermediate files
- **Minimal**: Remove everything except final output
- **Custom**: Let user specify per file type

#### 7. Auto-Fetch (Optional)
- Enable automatic detection of new recordings?
- If yes: source folder path, check frequency, and scheduling method
  - macOS: launchd plist (skill generates it)
  - Linux: cron job (skill generates it)
  - Windows: Task Scheduler XML (skill generates it)
  - Manual: user runs `python scripts/auto_fetch.py` themselves

### Config File Format

After onboarding, create `config.json` in the project root:

```json
{
  "target_language": "Korean",
  "whisper_language_code": "ko",
  "teacher_name": "Cathy",
  "student_name": "Jing",
  "input": {
    "source_dir": "~/Google Drive/Meet Recordings/Korean Lessons",
    "file_extensions": [".mp4", ".mov", ".m4v"],
    "input_type": "video",
    "filename_date_pattern": "Korean_Class_MM_DD_YYYY",
    "date_regex": "(?P<month>\\d{2})_(?P<day>\\d{2})_(?P<year>\\d{4})"
  },
  "analysis": {
    "provider": "anthropic",
    "model": "claude-sonnet-4-20250514",
    "max_tokens": 16000,
    "temperature": 0.3,
    "api_key_env": "ANTHROPIC_API_KEY"
  },
  "output": {
    "destination": "notion",
    "notion_database_id": "your-database-id",
    "obsidian_vault_dir": null,
    "markdown_dir": null,
    "anki_dir": null,
    "min_confidence": "medium"
  },
  "cleanup": {
    "mode": "recommended",
    "remove_full_audio": true,
    "remove_audio_chunks": true,
    "keep_transcript_json": true,
    "keep_analysis_json": true
  },
  "auto_fetch": {
    "enabled": false,
    "check_interval_minutes": null
  }
}
```

## Instructions

### Step 1: Environment Setup

Check prerequisites and install dependencies:

```bash
# Check Python version (need 3.10+)
python3 --version

# Check FFmpeg (needed for video/audio processing)
ffmpeg -version

# If FFmpeg missing:
# macOS: brew install ffmpeg
# Ubuntu: sudo apt install ffmpeg
# Windows: Download from https://ffmpeg.org/download.html

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# Install dependencies
pip install -r scripts/requirements.txt
```

### Step 2: Run Onboarding

```bash
python scripts/onboarding.py
```

This creates `config.json`, `.env`, and `prompt_template.md` with the user's settings. Verify the config looks correct before proceeding.

### Step 3: Process a Recording

**Single file (manual):**
```bash
python scripts/main_processor.py path/to/recording.mp4
```

**Audio-only input (no video extraction needed):**
```bash
python scripts/main_processor.py path/to/recording.mp3
```

**Skip output sending (just transcribe + analyze):**
```bash
python scripts/main_processor.py path/to/recording.mp4 --skip-output
```

**Reset and reprocess from scratch:**
```bash
python scripts/main_processor.py path/to/recording.mp4 --reset
```

**Override session date:**
```bash
python scripts/main_processor.py path/to/recording.mp4 --session-date 2026-03-17
```

### Step 4: Auto-Fetch (Optional)

If the user enabled auto-fetch during onboarding:

```bash
# Test it manually first
python scripts/auto_fetch.py

# Then install the scheduler
python scripts/auto_fetch.py --install-scheduler
```

The auto-fetch script:
1. Scans the configured source folder for new recordings
2. Uses fingerprinting (filename + modification time) to detect unprocessed files
3. Copies new files locally, runs the full pipeline, then cleans up the local copy
4. Logs everything to `output/auto_fetch.log`

### Step 5: File Renaming (Optional)

If the user's recordings come from Google Meet or Zoom with unhelpful default names, help them set up automatic renaming:

**For Google Meet (Google Drive):**
- Guide them to create a Google Apps Script that:
  1. Watches the Meet Recordings folder
  2. Renames files to `{Language}_Class_MM_DD_YYYY.mp4` format
  3. Moves them to a dedicated lessons folder
- See `references/recording-rename-guide.md` for the Apps Script template

**For Zoom:**
- Zoom saves as `GMT{timestamp}_Recording.mp4`
- The skill's date parser handles this format natively
- Or set up a rename script: `python scripts/rename_recordings.py`

### Pipeline Behavior Details

#### Resume Capability
Each session creates a `{session_name}_progress.json` tracking which steps completed:
- `audio_extracted` → FFmpeg chunking done
- `transcript_created` → Whisper transcription done
- `analysis_done` → Claude analysis done
- `sent_to_output` → Output delivery done

If the script stops mid-way (network error, API timeout, Ctrl+C), re-running the same command resumes from where it left off. No wasted API calls.

#### Audio Chunking Strategy
- Videos are split into 20-minute MP3 chunks at 32kbps mono 16kHz
- Each chunk is ~4.6MB, well under Whisper's 25MB limit
- An 85-minute lesson produces ~5 chunks
- Chunks are processed sequentially and combined into one transcript

#### Deduplication
When sending to Notion:
- Queries ALL existing entries in the database (paginated, 100 per batch)
- Extracts the target language text from each entry
- Skips any new item whose text already exists
- This prevents duplicates when re-running or processing overlapping content

#### Confidence Filtering
Claude assigns confidence to each extracted item:
- **High**: Explicitly taught by the teacher
- **Medium**: Used clearly in context
- **Low**: Ambiguous or tangential

Items below the configured `min_confidence` are filtered out EXCEPT teacher corrections (always included regardless of confidence).

#### Cleanup
After successful output delivery:
- Audio chunks are deleted immediately after transcription
- Full extracted audio is deleted after transcription
- Original recording is NEVER modified or deleted
- Transcript JSON and analysis JSON are kept by default (configurable)

## Examples

### Example 1: First-Time Setup for Korean Learner
User says: "I have Korean tutoring on Google Meet every Tuesday and want my lessons turned into Notion flashcards"

Actions:
1. Run onboarding: target_language=Korean, whisper_code=ko
2. Set up Google Drive source path for Meet recordings
3. Configure Notion output with their database
4. Set filename pattern for Google Meet recordings
5. Enable auto-fetch with Tuesday schedule
6. Process first recording as test

### Example 2: Spanish Learner with Audio Files
User says: "I record my Spanish lessons as voice memos on my phone, can you help me process them?"

Actions:
1. Run onboarding: target_language=Spanish, whisper_code=es
2. Set input_type=audio (skip video extraction step)
3. Ask where voice memos sync to (iCloud, Google Drive, local folder)
4. Configure Markdown output (simpler than Notion for casual learners)
5. Process one recording to verify quality

### Example 3: Re-analyze with Different Settings
User says: "The extraction missed some grammar points, can we re-analyze?"

Actions:
1. Reset from analysis step: `--reset-from analysis`
2. The transcript is preserved (no re-transcription needed)
3. Claude re-analyzes with same transcript
4. Re-send to output (deduplication handles overlap)

## Troubleshooting

### Error: FFmpeg not found
Install FFmpeg for your platform. On macOS: `brew install ffmpeg`. On Ubuntu: `sudo apt install ffmpeg`.

### Error: Whisper API rate limit
The OpenAI Whisper API has rate limits. If you hit them, wait 60 seconds and re-run — the pipeline will resume from the failed chunk.

### Error: Transcript is empty or gibberish
Check that the audio has speech in the target language. Whisper may produce poor results if:
- Audio quality is very low
- Multiple languages are mixed heavily
- The language code is wrong in config

### Error: LLM analysis returns no items
Ensure the transcript is long enough (at least a few hundred characters). Short transcripts may not contain extractable learning material. Check that teacher/student names match who is actually speaking. If using a smaller/local model, it may struggle with the JSON output format — try a larger model or simplify the prompt template.

### Error: LLM returns invalid JSON
Some models (especially smaller local ones) may not reliably produce valid JSON. Try: 1) a more capable model, 2) reducing the prompt complexity in `prompt_template.md`, 3) adding "Return ONLY valid JSON" emphasis to the prompt.

### Error: Notion duplicate check fails
Verify the Notion token has read access to the database. The database ID must be the raw ID from the URL (no hyphens needed, the script handles formatting).

### Error: Date not parsed from filename
Check the `filename_date_pattern` and `date_regex` in config.json. The skill falls back to today's date if parsing fails, but correct dates are important for tracking progress over time.
