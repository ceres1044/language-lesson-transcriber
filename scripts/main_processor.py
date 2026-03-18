#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Language Lesson Processor - Main Orchestrator
==============================================
Processes language lesson recordings into structured study notes.
Works with any non-English target language.

Usage:
    python main_processor.py path/to/recording.mp4
    python main_processor.py path/to/recording.mp3          # audio-only
    python main_processor.py path/to/recording.mp4 --reset   # start over
    python main_processor.py path/to/recording.mp4 --skip-output
    python main_processor.py path/to/recording.mp4 --session-date 2026-03-17
"""

import sys
import os
import re
import json
import argparse
import subprocess
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

from state_manager import StateManager, cleanup_files
from claude_analyzer import analyze_transcript, save_analysis
from output_sender import send_to_output, verify_notion_connection

load_dotenv()

AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".webm", ".avi", ".mkv"}


def load_config() -> dict:
    """Load config.json from script directory or parent."""
    script_dir = Path(__file__).resolve().parent
    for candidate in [script_dir / "config.json", script_dir.parent / "config.json"]:
        if candidate.exists():
            with open(candidate, "r", encoding="utf-8") as f:
                config = json.load(f)
            # Inject secrets from env vars (never stored in config.json)
            config["_secrets"] = {
                "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
                "anthropic_api_key": os.getenv("ANTHROPIC_API_KEY", ""),
                "notion_token": os.getenv("NOTION_TOKEN", ""),
            }
            return config

    # Fallback: build config from env vars (backwards compat)
    return {
        "target_language": os.getenv("TARGET_LANGUAGE", "Korean"),
        "whisper_language_code": os.getenv("WHISPER_LANGUAGE_CODE", "ko"),
        "teacher_name": os.getenv("TEACHER_NAME", "Teacher"),
        "student_name": os.getenv("STUDENT_NAME", "Student"),
        "input": {
            "input_type": "video",
            "date_regex": r"(?P<month>\d{2})_(?P<day>\d{2})_(?P<year>\d{4})",
        },
        "output": {
            "destination": os.getenv("OUTPUT_DESTINATION", "markdown"),
            "notion_database_id": os.getenv("NOTION_DATABASE_ID", ""),
            "markdown_dir": "output/markdown",
            "anki_dir": "output/anki",
            "min_confidence": os.getenv("CONFIDENCE_THRESHOLD", "medium"),
        },
        "cleanup": {"mode": "recommended"},
        "_secrets": {
            "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
            "anthropic_api_key": os.getenv("ANTHROPIC_API_KEY", ""),
            "notion_token": os.getenv("NOTION_TOKEN", ""),
        },
    }


# ---------------------------------------------------------------------------
# Pipeline steps
# ---------------------------------------------------------------------------

def print_step(step_num: int, total: int, title: str):
    """Print a visible progress header."""
    bar = f"[{'=' * step_num}{' ' * (total - step_num)}]"
    print(f"\n{'=' * 60}")
    print(f"  STEP {step_num}/{total}: {title}  {bar}")
    print(f"{'=' * 60}\n")


def get_media_duration(file_path: Path) -> float:
    """Get duration in seconds using FFprobe."""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(file_path),
        ]
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        return float(result.stdout.strip())
    except Exception as e:
        print(f"[warn] Could not get duration: {e}")
        return 0


def extract_audio_chunks(input_path: Path, output_dir: Path, session_name: str,
                         is_audio: bool = False) -> list:
    """
    Extract and chunk audio for Whisper.
    If input is already audio, just chunk it.
    If input is video, extract audio track first then chunk.
    """
    print("[step] Extracting audio in chunks...")

    duration = get_media_duration(input_path)
    if duration == 0:
        print("[error] Could not determine media duration")
        return []

    print(f"[info] Duration: {duration / 60:.1f} minutes")

    # 20-minute chunks at 32kbps mono = ~4.6MB each (under 25MB Whisper limit)
    chunk_duration = 20 * 60
    num_chunks = int(duration / chunk_duration) + 1

    if num_chunks == 1:
        print("[info] Short enough for single chunk")
    else:
        print(f"[info] Splitting into {num_chunks} chunks of ~20 minutes")

    chunk_files = []
    for i in range(num_chunks):
        start_time = i * chunk_duration
        chunk_path = output_dir / f"{session_name}_chunk_{i + 1}.mp3"

        cmd = [
            "ffmpeg", "-i", str(input_path),
            "-ss", str(start_time),
            "-t", str(chunk_duration),
            "-vn", "-acodec", "libmp3lame",
            "-ar", "16000", "-ac", "1",
            "-b:a", "32k",
            "-y", str(chunk_path),
        ]

        subprocess.run(cmd, check=True, capture_output=True)

        size_mb = chunk_path.stat().st_size / (1024 * 1024)
        print(f"  Chunk {i + 1}/{num_chunks}: {chunk_path.name} ({size_mb:.1f}MB)")
        chunk_files.append(chunk_path)

    return chunk_files


def transcribe_chunks(chunk_files: list, output_path: Path,
                      whisper_language: str, api_key: str) -> bool:
    """Transcribe audio chunks with OpenAI Whisper API and combine."""
    from openai import OpenAI

    print(f"[step] Transcribing {len(chunk_files)} chunk(s) with Whisper...")
    print(f"[info] Language: {whisper_language}")

    client = OpenAI(api_key=api_key)
    combined_text = []

    for i, chunk_path in enumerate(chunk_files, 1):
        print(f"  Transcribing chunk {i}/{len(chunk_files)}...")

        with open(chunk_path, "rb") as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language=whisper_language,
            )

        combined_text.append(transcript.text)
        print(f"  Chunk {i} done ({len(transcript.text)} chars)")

    full_transcript = " ".join(combined_text)

    transcript_data = {
        "text": full_transcript,
        "language": whisper_language,
        "chunks": len(chunk_files),
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(transcript_data, f, ensure_ascii=False, indent=2)

    print(f"\n[ok] Transcript saved: {output_path.name}")
    print(f"[info] Total length: {len(full_transcript)} characters")
    print(f"[info] Preview: {full_transcript[:200]}...")

    # Clean up chunk files immediately
    print(f"\n[cleanup] Removing {len(chunk_files)} audio chunk(s)...")
    for chunk_path in chunk_files:
        try:
            chunk_path.unlink()
        except Exception as e:
            print(f"  [warn] Could not delete {chunk_path.name}: {e}")

    return True


def parse_session_date(session_name: str, config: dict) -> Optional[str]:
    """
    Parse session date from filename using config's date_regex.
    Falls back to common patterns if no regex configured.
    """
    # Try ISO format first (YYYY-MM-DD)
    if len(session_name) >= 10 and session_name[:10].count("-") == 2:
        candidate = session_name[:10]
        if all(c.isdigit() or c == "-" for c in candidate):
            return candidate

    # Try config regex
    date_regex = config.get("input", {}).get("date_regex", "")
    if date_regex:
        m = re.search(date_regex, session_name)
        if m:
            groups = m.groupdict()
            if "year" in groups and "month" in groups and "day" in groups:
                return f"{groups['year']}-{groups['month'].zfill(2)}-{groups['day'].zfill(2)}"

    # Fallback: try MM_DD_YYYY pattern
    parts = session_name.split("_")
    if len(parts) >= 3:
        mm, dd, yyyy = parts[-3], parts[-2], parts[-1]
        if mm.isdigit() and dd.isdigit() and yyyy.isdigit() and len(yyyy) == 4:
            return f"{yyyy}-{mm.zfill(2)}-{dd.zfill(2)}"

    # Fallback: try Zoom-style GMT timestamp
    zoom_match = re.search(r"GMT(\d{4})(\d{2})(\d{2})", session_name)
    if zoom_match:
        return f"{zoom_match.group(1)}-{zoom_match.group(2)}-{zoom_match.group(3)}"

    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Process a language lesson recording into study notes"
    )
    parser.add_argument("recording", help="Path to video or audio file")
    parser.add_argument("--reset", action="store_true", help="Start from scratch")
    parser.add_argument("--skip-output", action="store_true", help="Skip sending to output")
    parser.add_argument("--session-date", help="Override session date (YYYY-MM-DD)")
    parser.add_argument("--reset-from", choices=[
        "audio_extracted", "transcript_created", "analysis_done", "sent_to_output"
    ], help="Reset from a specific step onwards")

    args = parser.parse_args()

    recording_path = Path(args.recording)
    if not recording_path.exists():
        print(f"[error] File not found: {recording_path}")
        sys.exit(1)

    config = load_config()

    # Determine if input is audio or video
    ext = recording_path.suffix.lower()
    is_audio = ext in AUDIO_EXTENSIONS
    if ext not in AUDIO_EXTENSIONS and ext not in VIDEO_EXTENSIONS:
        print(f"[error] Unsupported file format: {ext}")
        print(f"[info] Supported: {', '.join(sorted(AUDIO_EXTENSIONS | VIDEO_EXTENSIONS))}")
        sys.exit(1)

    # Check API keys
    secrets = config.get("_secrets", {})
    missing = []
    # Whisper always needs OpenAI key
    if not secrets.get("openai_api_key"):
        missing.append("OPENAI_API_KEY")
    # Analysis key depends on provider
    analysis_provider = config.get("analysis", {}).get("provider", "anthropic")
    if analysis_provider == "anthropic" and not secrets.get("anthropic_api_key"):
        missing.append("ANTHROPIC_API_KEY")
    elif analysis_provider == "openai" and not secrets.get("openai_api_key"):
        pass  # already checked above
    elif analysis_provider == "openai_compatible":
        key_env = config.get("analysis", {}).get("api_key_env", "LLM_API_KEY")
        if not os.getenv(key_env, ""):
            missing.append(key_env)
    dest = config.get("output", {}).get("destination", "markdown")
    if dest == "notion":
        if not secrets.get("notion_token"):
            missing.append("NOTION_TOKEN")
        if not config.get("output", {}).get("notion_database_id"):
            missing.append("NOTION_DATABASE_ID")

    if missing and not args.skip_output:
        # Whisper key is always required; others depend on provider/output
        required = [m for m in missing if m in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY")]
        if required:
            print(f"[error] Missing required: {', '.join(required)}")
            print("[info] Set them in .env or environment variables")
            sys.exit(1)
        if missing:
            print(f"[warn] Missing for output: {', '.join(missing)}")

    # Initialize state
    session_name = recording_path.stem
    script_dir = Path(__file__).resolve().parent
    output_dir = script_dir.parent / "output"
    output_dir.mkdir(exist_ok=True)

    state = StateManager(session_name, str(output_dir))

    if args.reset:
        print("[info] Resetting all progress...")
        state.reset()
    elif args.reset_from:
        print(f"[info] Resetting from {args.reset_from} onwards...")
        state.reset(args.reset_from)

    target_lang = config.get("target_language", "Korean")
    teacher = config.get("teacher_name", "Teacher")
    student = config.get("student_name", "Student")
    whisper_lang = config.get("whisper_language_code", "ko")
    total_steps = 3 if args.skip_output else 4

    print(f"\n{'=' * 60}")
    print(f"  {target_lang.upper()} LESSON PROCESSOR")
    print(f"{'=' * 60}")
    print(f"  Student: {student}")
    print(f"  Teacher: {teacher}")
    print(f"  Session: {session_name}")
    print(f"  Input type: {'audio' if is_audio else 'video'}")
    print(f"\n{state.get_summary()}\n")

    # Session date
    if args.session_date:
        session_date = args.session_date
    else:
        parsed = parse_session_date(session_name, config)
        if parsed:
            session_date = parsed
        else:
            from datetime import datetime
            session_date = datetime.now().strftime("%Y-%m-%d")
            print(f"[warn] Could not parse date from filename, using today: {session_date}")

    transcript_path = output_dir / f"{session_name}.json"
    analysis_path = output_dir / f"{session_name}_analysis.json"

    # STEP 1: Extract audio chunks
    step = 1
    chunk_files = []
    if not state.is_completed("audio_extracted"):
        print_step(step, total_steps, "EXTRACT AUDIO" if not is_audio else "CHUNK AUDIO")
        chunk_files = extract_audio_chunks(recording_path, output_dir, session_name, is_audio)
        if chunk_files:
            state.state.setdefault("metadata", {})["chunk_files"] = [
                str(Path(f).resolve()) for f in chunk_files
            ]
            state.mark_completed("audio_extracted", video_path=str(recording_path))
        else:
            print("[error] Audio extraction failed")
            sys.exit(1)
    else:
        print(f"\n[skip] Audio already extracted")
        saved = state.state.get("metadata", {}).get("chunk_files", [])
        chunk_files = [Path(f) for f in saved if Path(f).exists()]
        if not chunk_files and not state.is_completed("transcript_created"):
            print("[warn] Chunk files missing, re-extracting...")
            state.state["steps_completed"]["audio_extracted"] = False
            chunk_files = extract_audio_chunks(recording_path, output_dir, session_name, is_audio)
            if chunk_files:
                state.state.setdefault("metadata", {})["chunk_files"] = [
                    str(Path(f).resolve()) for f in chunk_files
                ]
                state.mark_completed("audio_extracted", video_path=str(recording_path))

    # STEP 2: Transcribe
    step = 2
    if not state.is_completed("transcript_created"):
        print_step(step, total_steps, "TRANSCRIBE")
        success = transcribe_chunks(
            chunk_files, transcript_path,
            whisper_lang, secrets.get("openai_api_key", ""),
        )
        if success:
            state.mark_completed("transcript_created", transcript_path=str(transcript_path))
        else:
            print("[error] Transcription failed")
            sys.exit(1)
    else:
        print(f"\n[skip] Transcript already exists")

    # STEP 3: Analyze with Claude
    step = 3
    if not state.is_completed("analysis_done"):
        print_step(step, total_steps, "ANALYZE WITH CLAUDE")

        with open(transcript_path, "r", encoding="utf-8") as f:
            transcript_data = json.load(f)
        transcript_text = transcript_data.get("text", "")

        print(f"[info] Transcript: {len(transcript_text)} characters")
        print("[info] Analyzing (this may take 1-2 minutes)...")

        analysis = analyze_transcript(
            transcript_text, session_date,
            config=config,
            target_language=target_lang,
            teacher_name=teacher,
            student_name=student,
        )

        if analysis and save_analysis(analysis, str(analysis_path)):
            total = analysis.get("total_items_extracted", 0)
            stats = analysis.get("statistics", {})
            print(f"\n[ok] Analysis complete!")
            print(f"[info] Extracted {total} items:")
            print(f"  Vocabulary: {stats.get('vocabulary_count', 0)}")
            print(f"  Phrases: {stats.get('phrase_count', 0)}")
            print(f"  Grammar: {stats.get('grammar_count', 0)}")
            print(f"  Corrections: {stats.get('correction_count', 0)}")

            state.mark_completed(
                "analysis_done",
                analysis_path=str(analysis_path),
                session_date=session_date,
                total_items_extracted=total,
            )
        else:
            print("[error] Analysis failed")
            sys.exit(1)
    else:
        print(f"\n[skip] Analysis already complete")

    # STEP 4: Send to output
    step = 4
    if not state.is_completed("sent_to_output") and not args.skip_output:
        print_step(step, total_steps, f"SEND TO {dest.upper()}")

        if dest == "notion":
            print("[info] Verifying Notion connection...")
            ok, msg = verify_notion_connection(
                secrets.get("notion_token", ""),
                config.get("output", {}).get("notion_database_id", ""),
            )
            print(msg)
            if not ok:
                print("[info] Skipping output due to connection failure")
                print("[info] Fix the issue and re-run (pipeline will resume here)")
                sys.exit(1)

        result = send_to_output(analysis_path, config)
        if result.get("success", 0) > 0 or result.get("filtered", 0) == 0:
            state.mark_completed("sent_to_output")
    elif args.skip_output:
        print(f"\n[skip] Output skipped (--skip-output)")
    else:
        print(f"\n[skip] Already sent to output")

    # Cleanup
    cleanup_files(state, config)

    # Done
    print(f"\n{'=' * 60}")
    print(f"  PROCESSING COMPLETE")
    print(f"{'=' * 60}")
    print(f"  Files:")
    print(f"    Transcript: {transcript_path.name}")
    print(f"    Analysis:   {analysis_path.name}")
    print(f"    Progress:   {state.state_file.name}")
    if not args.skip_output and state.is_completed("sent_to_output"):
        print(f"\n  Output sent to: {dest}")
    print(f"\n  To reprocess: python {sys.argv[0]} {recording_path} --reset")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[cancelled] Processing stopped")
        sys.exit(1)
    except Exception as e:
        print(f"\n[error] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
