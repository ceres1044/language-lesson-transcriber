#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
State Manager for Language Lesson Pipeline
==========================================
Tracks progress so processing can resume after interruption.
Works with any target language.
"""

import json
import glob
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional


class StateManager:
    """Manages pipeline state across script runs"""

    def __init__(self, session_name: str, output_dir: str = "output"):
        self.session_name = session_name
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        self.state_file = self.output_dir / f"{session_name}_progress.json"
        self.state = self.load_state()

    def load_state(self) -> Dict[str, Any]:
        """Load existing state or create new"""
        if self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        return {
            "session_name": self.session_name,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "steps_completed": {
                "video_fetched": False,
                "audio_extracted": False,
                "transcript_created": False,
                "analysis_done": False,
                "sent_to_output": False,
            },
            "files": {
                "video_path": None,
                "audio_path": None,
                "transcript_path": None,
                "analysis_path": None,
            },
            "metadata": {
                "session_date": None,
                "duration_seconds": None,
                "total_items_extracted": None,
                "chunk_files": [],
            },
        }

    def save_state(self):
        """Save current state"""
        self.state["updated_at"] = datetime.now().isoformat()
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)

    def mark_completed(self, step: str, **kwargs):
        """Mark a step as completed with optional metadata"""
        if step in self.state["steps_completed"]:
            self.state["steps_completed"][step] = True

        for key, value in kwargs.items():
            if key in self.state["files"]:
                self.state["files"][key] = str(value) if value else None
            elif key in self.state.get("metadata", {}):
                self.state["metadata"][key] = value

        self.save_state()

    def is_completed(self, step: str) -> bool:
        """Check if a step is completed"""
        return self.state["steps_completed"].get(step, False)

    def get_file(self, file_type: str) -> Optional[Path]:
        """Get path to a file"""
        path_str = self.state["files"].get(file_type)
        if path_str and Path(path_str).exists():
            return Path(path_str)
        return None

    def reset(self, step: str = None):
        """Reset progress (optionally from a specific step onwards)"""
        reset_order = [
            "video_fetched",
            "audio_extracted",
            "transcript_created",
            "analysis_done",
            "sent_to_output",
        ]

        if step is None:
            for key in self.state["steps_completed"]:
                self.state["steps_completed"][key] = False
        elif step in reset_order:
            idx = reset_order.index(step)
            for s in reset_order[idx:]:
                self.state["steps_completed"][s] = False

        self.save_state()

    def get_summary(self) -> str:
        """Get human-readable progress summary"""
        steps = self.state["steps_completed"]
        completed = [k for k, v in steps.items() if v]

        lines = [
            f"Session: {self.session_name}",
            f"Progress: {len(completed)}/{len(steps)} steps completed",
            "",
        ]

        status_icon = {True: "done", False: "    "}
        for step, done in steps.items():
            lines.append(f"  [{status_icon[done]}] {step.replace('_', ' ').title()}")

        return "\n".join(lines)


def cleanup_files(state: StateManager, config: dict):
    """
    Clean up intermediate files based on user's cleanup preferences.

    config cleanup modes:
    - "recommended": remove audio, keep transcripts and analysis
    - "keep_all": don't delete anything
    - "minimal": remove everything except final output
    - "custom": per-file-type settings
    """
    mode = config.get("cleanup", {}).get("mode", "recommended")

    if mode == "keep_all":
        print("[cleanup] Keeping all files (keep_all mode)")
        return

    cleanup_conf = config.get("cleanup", {})

    # Remove audio chunks
    if mode in ("recommended", "minimal") or cleanup_conf.get("remove_audio_chunks", False):
        chunk_files = state.state.get("metadata", {}).get("chunk_files", [])
        for chunk_path in chunk_files:
            p = Path(chunk_path)
            if p.exists():
                try:
                    p.unlink()
                    print(f"[cleanup] Deleted audio chunk: {p.name}")
                except Exception as e:
                    print(f"[cleanup] Could not delete {p.name}: {e}")

    # Remove full extracted audio
    if mode in ("recommended", "minimal") or cleanup_conf.get("remove_full_audio", False):
        audio_path = state.get_file("audio_path")
        if audio_path and audio_path.exists():
            try:
                audio_path.unlink()
                print(f"[cleanup] Deleted audio: {audio_path.name}")
            except Exception as e:
                print(f"[cleanup] Could not delete audio: {e}")

    # Minimal mode also removes transcript and analysis
    if mode == "minimal":
        for ftype in ("transcript_path", "analysis_path"):
            fpath = state.get_file(ftype)
            if fpath and fpath.exists():
                try:
                    fpath.unlink()
                    print(f"[cleanup] Deleted: {fpath.name}")
                except Exception as e:
                    print(f"[cleanup] Could not delete {fpath.name}: {e}")
    elif not cleanup_conf.get("keep_transcript_json", True):
        tp = state.get_file("transcript_path")
        if tp and tp.exists():
            tp.unlink()
            print(f"[cleanup] Deleted transcript: {tp.name}")

    if mode != "minimal" and not cleanup_conf.get("keep_analysis_json", True):
        ap = state.get_file("analysis_path")
        if ap and ap.exists():
            ap.unlink()
            print(f"[cleanup] Deleted analysis: {ap.name}")
