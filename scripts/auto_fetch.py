#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auto-Fetch: Watch a folder for new recordings and process them.
===============================================================
Detects new files via fingerprinting (filename + modification time).
Supports optional scheduler installation (launchd, cron).

Usage:
    python auto_fetch.py                    # Run once (detect & process new)
    python auto_fetch.py --install-scheduler  # Set up automatic scheduling
"""

import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent

VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".webm", ".avi", ".mkv"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
ALL_EXTS = VIDEO_EXTS | AUDIO_EXTS


def load_config() -> dict:
    for candidate in [_SCRIPT_DIR / "config.json", _PROJECT_ROOT / "config.json"]:
        if candidate.exists():
            with open(candidate, "r", encoding="utf-8") as f:
                return json.load(f)
    return {}


def log(message: str, log_file: Path):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")


def load_state(state_file: Path) -> dict:
    if state_file.exists():
        try:
            return json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            return {"processed": {}}
    return {"processed": {}}


def save_state(state: dict, state_file: Path):
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")


def list_recordings(source_dir: Path, extensions: set) -> list:
    if not source_dir.exists():
        return []
    return sorted(
        [p for p in source_dir.iterdir() if p.is_file() and p.suffix.lower() in extensions],
        key=lambda p: p.stat().st_mtime,
    )


def run_processor(local_path: Path) -> bool:
    processor = _SCRIPT_DIR / "main_processor.py"
    cmd = [sys.executable, str(processor), str(local_path)]
    result = subprocess.run(cmd, cwd=str(_PROJECT_ROOT))
    return result.returncode == 0


def install_scheduler(config: dict):
    """Generate and install a scheduler for the current platform."""
    system = platform.system()
    auto_conf = config.get("auto_fetch", {})
    interval = auto_conf.get("check_interval_minutes", 60)

    if system == "Darwin":
        _install_launchd(interval)
    elif system == "Linux":
        _install_cron(interval)
    else:
        print(f"[info] Automatic scheduling not supported on {system}")
        print(f"[info] Run manually: python {__file__}")
        print(f"[info] Or set up Windows Task Scheduler to run this script every {interval} minutes")


def _install_launchd(interval_minutes: int):
    """Generate and load a macOS launchd plist."""
    label = "com.language-lesson-transcriber.autofetch"
    plist_dir = Path.home() / "Library" / "LaunchAgents"
    plist_path = plist_dir / f"{label}.plist"

    python_path = sys.executable
    script_path = str(Path(__file__).resolve())

    plist_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{python_path}</string>
        <string>{script_path}</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{str(_PROJECT_ROOT)}</string>
    <key>StartInterval</key>
    <integer>{interval_minutes * 60}</integer>
    <key>StandardOutPath</key>
    <string>{str(_PROJECT_ROOT / 'output' / 'auto_fetch.stdout.log')}</string>
    <key>StandardErrorPath</key>
    <string>{str(_PROJECT_ROOT / 'output' / 'auto_fetch.stderr.log')}</string>
    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
"""
    plist_dir.mkdir(parents=True, exist_ok=True)
    plist_path.write_text(plist_content)
    print(f"[ok] Created plist: {plist_path}")
    print(f"[info] To load:   launchctl load {plist_path}")
    print(f"[info] To unload: launchctl unload {plist_path}")


def _install_cron(interval_minutes: int):
    """Print cron entry for the user to install."""
    python_path = sys.executable
    script_path = str(Path(__file__).resolve())
    log_path = str(_PROJECT_ROOT / "output" / "auto_fetch.cron.log")

    cron_line = f"*/{interval_minutes} * * * * cd {_PROJECT_ROOT} && {python_path} {script_path} >> {log_path} 2>&1"
    print(f"[info] Add this line to your crontab (crontab -e):")
    print(f"  {cron_line}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Auto-fetch and process new recordings")
    parser.add_argument("--install-scheduler", action="store_true", help="Set up auto scheduling")
    args = parser.parse_args()

    config = load_config()

    if args.install_scheduler:
        install_scheduler(config)
        return

    output_dir = _PROJECT_ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    log_file = output_dir / "auto_fetch.log"
    state_file = output_dir / "auto_fetch_state.json"

    log("Auto-fetch run started", log_file)

    state = load_state(state_file)
    processed = state.get("processed", {})

    # Source directory from config
    source_dir_str = config.get("input", {}).get("source_dir", "")
    if not source_dir_str:
        log("No source_dir configured in config.json", log_file)
        print("[error] No source_dir configured. Run onboarding first.")
        return

    source_dir = Path(os.path.expanduser(source_dir_str))
    if not source_dir.exists():
        log(f"Source directory not found: {source_dir}", log_file)
        print(f"[error] Source directory not found: {source_dir}")
        return

    # Determine which extensions to look for
    input_type = config.get("input", {}).get("input_type", "video")
    if input_type == "audio":
        exts = AUDIO_EXTS
    elif input_type == "video":
        exts = VIDEO_EXTS
    else:
        exts = ALL_EXTS

    # Also check configured extensions
    configured_exts = config.get("input", {}).get("file_extensions", [])
    if configured_exts:
        exts = {e if e.startswith(".") else f".{e}" for e in configured_exts}

    recordings_dir = _PROJECT_ROOT / "recordings"
    recordings_dir.mkdir(parents=True, exist_ok=True)

    recordings = list_recordings(source_dir, exts)
    if not recordings:
        log("No recordings found in source folder", log_file)
        print("[info] No recordings found")
        return

    new_count = 0
    for rec_path in recordings:
        rec_key = f"{rec_path.name}:{rec_path.stat().st_mtime}"
        if rec_key in processed:
            continue

        new_count += 1
        log(f"New recording detected: {rec_path.name}", log_file)
        print(f"[new] {rec_path.name}")

        local_copy = recordings_dir / rec_path.name
        try:
            shutil.copy2(rec_path, local_copy)
            log(f"Copied to local: {local_copy}", log_file)

            success = run_processor(local_copy)
            if success:
                log(f"Processed successfully: {rec_path.name}", log_file)
                processed[rec_key] = {
                    "name": rec_path.name,
                    "processed_at": datetime.now().isoformat(),
                }
                # Remove local copy
                try:
                    local_copy.unlink(missing_ok=True)
                    log(f"Deleted local copy: {local_copy}", log_file)
                except Exception as e:
                    log(f"Failed to delete local copy: {e}", log_file)
            else:
                log(f"Processing failed: {rec_path.name}", log_file)
                print(f"[error] Processing failed: {rec_path.name}")
        except Exception as e:
            log(f"Error handling {rec_path.name}: {e}", log_file)
            print(f"[error] {rec_path.name}: {e}")

    if new_count == 0:
        print("[info] No new recordings to process")

    state["processed"] = processed
    save_state(state, state_file)
    log("Auto-fetch run completed", log_file)


if __name__ == "__main__":
    main()
