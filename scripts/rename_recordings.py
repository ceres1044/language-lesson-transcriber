#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rename Recordings: Normalize recording filenames with lesson dates.
===================================================================
Renames files from platform-specific formats to a consistent pattern
that the processor can extract dates from.

Supports:
- Google Meet:  "Korean class-20260317T140000Z.mp4" -> "Korean_Class_03_17_2026.mp4"
- Zoom:         "GMT20260317-140000_Recording.mp4"   -> "Korean_Class_03_17_2026.mp4"
- Custom:       Any file -> prompted for date

Usage:
    python rename_recordings.py                    # Interactive
    python rename_recordings.py --source ~/recordings --dry-run
    python rename_recordings.py --auto             # Auto-detect and rename
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent

VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".webm", ".avi", ".mkv"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
ALL_EXTS = VIDEO_EXTS | AUDIO_EXTS

# Patterns for extracting dates from common recording platforms
PLATFORM_PATTERNS = [
    # Google Meet: "Korean class-20260317T140000Z.mp4"
    (r"(\d{4})(\d{2})(\d{2})T\d{6}", "Google Meet"),
    # Zoom: "GMT20260317-140000_Recording.mp4"
    (r"GMT(\d{4})(\d{2})(\d{2})-\d{6}", "Zoom"),
    # ISO prefix: "2026-03-17_lesson.mp3"
    (r"^(\d{4})-(\d{2})-(\d{2})", "ISO date"),
    # US date: "03-17-2026" or "03_17_2026"
    (r"(\d{2})[-_](\d{2})[-_](\d{4})", "US date"),
]


def load_config() -> dict:
    for candidate in [_SCRIPT_DIR / "config.json", _PROJECT_ROOT / "config.json"]:
        if candidate.exists():
            with open(candidate, "r", encoding="utf-8") as f:
                return json.load(f)
    return {}


def extract_date(filename: str) -> tuple:
    """Try to extract a date from filename. Returns (year, month, day) or None."""
    for pattern, platform_name in PLATFORM_PATTERNS:
        m = re.search(pattern, filename)
        if m:
            groups = m.groups()
            if len(groups) == 3:
                # Check if it's US date format (MM-DD-YYYY)
                if platform_name == "US date":
                    return (groups[2], groups[0], groups[1])
                return groups  # (YYYY, MM, DD)
    return None


def generate_new_name(date_tuple: tuple, language: str, ext: str) -> str:
    """Generate standardized filename."""
    year, month, day = date_tuple
    return f"{language}_Class_{month}_{day}_{year}{ext}"


def main():
    parser = argparse.ArgumentParser(description="Rename recording files with lesson dates")
    parser.add_argument("--source", help="Directory containing recordings")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be renamed")
    parser.add_argument("--auto", action="store_true", help="Auto-detect dates without prompting")
    args = parser.parse_args()

    config = load_config()
    language = config.get("target_language", "Language")

    source_dir = args.source or config.get("input", {}).get("source_dir", "")
    if not source_dir:
        source_dir = input("Path to recordings folder: ").strip()
    source_dir = Path(os.path.expanduser(source_dir))

    if not source_dir.exists():
        print(f"[error] Directory not found: {source_dir}")
        sys.exit(1)

    files = sorted(
        [f for f in source_dir.iterdir() if f.is_file() and f.suffix.lower() in ALL_EXTS],
        key=lambda p: p.stat().st_mtime,
    )

    if not files:
        print("[info] No recording files found")
        return

    print(f"[info] Found {len(files)} recording(s) in {source_dir}\n")

    renamed = 0
    for f in files:
        date_tuple = extract_date(f.name)

        if date_tuple:
            new_name = generate_new_name(date_tuple, language, f.suffix)
            print(f"  {f.name}")
            print(f"  -> {new_name}")

            if not args.dry_run:
                if args.auto or input("  Rename? (Y/n): ").strip().lower() in ("", "y", "yes"):
                    new_path = f.parent / new_name
                    if new_path.exists():
                        print(f"  [skip] {new_name} already exists")
                    else:
                        f.rename(new_path)
                        print(f"  [ok] Renamed")
                        renamed += 1
                else:
                    print(f"  [skip] Skipped")
            print()
        else:
            print(f"  {f.name}")
            print(f"  [?] Could not detect date automatically")
            if not args.dry_run and not args.auto:
                date_str = input("  Enter date (MM/DD/YYYY) or press Enter to skip: ").strip()
                if date_str:
                    try:
                        parts = date_str.replace("-", "/").split("/")
                        date_tuple = (parts[2], parts[0], parts[1])
                        new_name = generate_new_name(date_tuple, language, f.suffix)
                        new_path = f.parent / new_name
                        f.rename(new_path)
                        print(f"  -> {new_name} [ok]")
                        renamed += 1
                    except (IndexError, ValueError):
                        print(f"  [skip] Invalid date format")
            print()

    action = "Would rename" if args.dry_run else "Renamed"
    print(f"\n[done] {action} {renamed}/{len(files)} files")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[cancelled]")
        sys.exit(1)
