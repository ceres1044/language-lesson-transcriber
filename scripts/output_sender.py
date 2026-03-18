#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Output Sender for Language Lesson Materials
============================================
Sends analyzed materials to the user's chosen destination:
- Notion database (with deduplication)
- Markdown files
- Anki CSV (spaced repetition cards)
"""

import csv
import json
from pathlib import Path
from typing import Dict, Any, Optional, Set
from datetime import datetime

import requests

# Optional imports — only needed for specific output modes
try:
    from notion_client import Client as NotionClient
except ImportError:
    NotionClient = None


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

CONFIDENCE_LEVELS = {"high": 2, "medium": 1, "low": 0}
TYPE_MAP = {
    "vocabulary": "Vocabulary",
    "phrase": "Phrase",
    "grammar": "Grammar Point",
    "correction": "Teacher Correction",
}
CONFIDENCE_DISPLAY = {
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}


def load_analysis(analysis_path: Path) -> dict:
    with open(analysis_path, "r", encoding="utf-8") as f:
        return json.load(f)


def filter_materials(materials: list, existing_texts: Set[str],
                     min_confidence: str = "medium",
                     skip_duplicates: bool = True) -> tuple[list, dict]:
    """Filter materials by confidence and deduplication. Returns (filtered, stats)."""
    min_level = CONFIDENCE_LEVELS.get(min_confidence, 1)

    filtered = []
    duplicates_skipped = 0
    low_quality_skipped = 0

    for item in materials:
        text = item.get("target_text", "") or item.get("korean", "")
        conf = item.get("confidence", "medium")
        level = CONFIDENCE_LEVELS.get(conf, 0)

        if skip_duplicates and text in existing_texts:
            duplicates_skipped += 1
            continue

        if level < min_level and item.get("type") != "correction":
            low_quality_skipped += 1
            continue

        filtered.append(item)

    stats = {
        "total": len(materials),
        "filtered": len(filtered),
        "duplicates_skipped": duplicates_skipped,
        "low_quality_skipped": low_quality_skipped,
        "success": 0,
        "failed": 0,
        "errors": [],
    }
    return filtered, stats


def format_examples(item: dict) -> str:
    """Format example sentences into readable text."""
    examples = item.get("examples", [])
    lines = []
    for ex in examples:
        t = ex.get("target", "") or ex.get("korean", "")
        e = ex.get("english", "")
        if t and e:
            lines.append(f"{t}\n  -> {e}")
    return "\n\n".join(lines)


def format_notes(item: dict) -> str:
    """Build notes string including correction details."""
    parts = []
    context = item.get("context_from_class", "")
    if context:
        parts.append(f"From class: {context}")

    if item.get("type") == "correction":
        corr = item.get("correction_details", {})
        if corr:
            parts.append(f"Incorrect: {corr.get('incorrect', '')}")
            parts.append(f"Correct: {corr.get('correct', '')}")
            if corr.get("explanation"):
                parts.append(f"Why: {corr['explanation']}")

    if item.get("notes"):
        parts.append(item["notes"])

    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Notion output
# ---------------------------------------------------------------------------

def _notion_get_existing(notion_token: str, database_id: str) -> Set[str]:
    """Query all existing entries from Notion database for deduplication."""
    # Format database ID with hyphens
    db_id = database_id.replace("-", "")
    formatted_id = f"{db_id[0:8]}-{db_id[8:12]}-{db_id[12:16]}-{db_id[16:20]}-{db_id[20:]}"

    url = f"https://api.notion.com/v1/databases/{formatted_id}/query"
    headers = {
        "Authorization": f"Bearer {notion_token}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }

    existing = set()
    has_more = True
    start_cursor = None
    page_count = 0

    while has_more:
        payload = {"page_size": 100}
        if start_cursor:
            payload["start_cursor"] = start_cursor

        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

        for page in data.get("results", []):
            # Try common title property names
            for prop_name in ("Korean", "Target", "Word", "Title"):
                title_prop = page["properties"].get(prop_name, {})
                title_content = title_prop.get("title", [])
                if title_content:
                    existing.add(title_content[0]["text"]["content"])
                    break

        has_more = data.get("has_more", False)
        start_cursor = data.get("next_cursor")
        page_count += len(data.get("results", []))

    print(f"  Found {len(existing)} existing entries (scanned {page_count} pages)")
    return existing


def send_to_notion(analysis_path: Path, notion_token: str, database_id: str,
                   target_language: str = "Korean",
                   skip_duplicates: bool = True,
                   min_confidence: str = "medium") -> dict:
    """Send analysis results to Notion database with deduplication."""
    if NotionClient is None:
        print("[error] notion-client package not installed. Run: pip install notion-client")
        return {"success": 0, "failed": 0, "errors": ["notion-client not installed"]}

    analysis = load_analysis(analysis_path)
    notion = NotionClient(auth=notion_token)
    session_date = analysis.get("session_date", datetime.now().strftime("%Y-%m-%d"))
    materials = analysis.get("learning_materials", [])

    existing = set()
    if skip_duplicates:
        print("[notion] Checking for existing entries...")
        try:
            existing = _notion_get_existing(notion_token, database_id)
        except Exception as e:
            print(f"[warn] Could not check for duplicates: {e}")

    filtered, stats = filter_materials(materials, existing, min_confidence, skip_duplicates)

    print(f"\n[notion] Sending {len(filtered)} items...")
    print(f"[notion] Session Date: {session_date}")

    # Title property name — use "Target" as the generic name
    # (users can rename in Notion later)
    title_prop = "Target" if target_language != "Korean" else "Korean"

    for i, item in enumerate(filtered, 1):
        try:
            item_type = TYPE_MAP.get(item.get("type", "vocabulary"), "Vocabulary")
            conf_display = CONFIDENCE_DISPLAY.get(item.get("confidence", "medium"), "Medium")
            target_text = item.get("target_text", "") or item.get("korean", "")
            english_text = item.get("english", "")
            example_text = format_examples(item)
            notes_text = format_notes(item)

            notion.pages.create(
                parent={"database_id": database_id},
                properties={
                    title_prop: {
                        "title": [{"text": {"content": target_text[:2000]}}]
                    },
                    "English": {
                        "rich_text": [{"text": {"content": english_text[:2000]}}]
                    },
                    "Type": {
                        "select": {"name": item_type}
                    },
                    "Example": {
                        "rich_text": [{"text": {"content": example_text[:2000]}}]
                    },
                    "Confidence": {
                        "select": {"name": conf_display}
                    },
                    "Session Date": {
                        "date": {"start": session_date}
                    },
                    "Status": {
                        "select": {"name": "To Review"}
                    },
                    "Notes": {
                        "rich_text": [{"text": {"content": notes_text[:2000]}}]
                    },
                },
            )

            stats["success"] += 1
            print(f"  [{i}/{len(filtered)}] {item_type}: {target_text[:40]}")

        except Exception as e:
            stats["failed"] += 1
            error_msg = f"{item.get('target_text', 'unknown')}: {str(e)}"
            stats["errors"].append(error_msg)
            print(f"  [{i}/{len(filtered)}] Failed: {error_msg}")

    _print_stats(stats)
    return stats


def verify_notion_connection(notion_token: str, database_id: str) -> tuple[bool, str]:
    """Verify connection to Notion database."""
    if NotionClient is None:
        return False, "[error] notion-client package not installed"
    try:
        notion = NotionClient(auth=notion_token)
        notion.databases.retrieve(database_id=database_id)
        return True, "[ok] Connected to Notion database"
    except Exception as e:
        error_str = str(e).lower()
        if "object_not_found" in error_str:
            return False, "[error] Database not found. Check your database ID."
        elif "unauthorized" in error_str:
            return False, "[error] Unauthorized. Check your Notion token and integration permissions."
        return False, f"[error] Connection error: {str(e)[:200]}"


# ---------------------------------------------------------------------------
# Markdown output
# ---------------------------------------------------------------------------

def send_to_markdown(analysis_path: Path, output_dir: Path,
                     target_language: str = "Korean",
                     min_confidence: str = "medium") -> dict:
    """Write analysis results to a Markdown file."""
    analysis = load_analysis(analysis_path)
    session_date = analysis.get("session_date", datetime.now().strftime("%Y-%m-%d"))
    materials = analysis.get("learning_materials", [])

    filtered, stats = filter_materials(materials, set(), min_confidence, skip_duplicates=False)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    md_path = output_dir / f"lesson_{session_date}.md"

    # Group by type
    groups = {}
    for item in filtered:
        t = item.get("type", "vocabulary")
        groups.setdefault(t, []).append(item)

    lines = [
        f"# {target_language} Lesson - {session_date}",
        "",
        f"**Items extracted:** {len(filtered)}",
        "",
    ]

    for type_key, type_label in TYPE_MAP.items():
        items = groups.get(type_key, [])
        if not items:
            continue

        lines.append(f"## {type_label} ({len(items)})")
        lines.append("")
        lines.append(f"| {target_language} | English | Confidence | Examples |")
        lines.append("|---|---|---|---|")

        for item in items:
            text = item.get("target_text", "") or item.get("korean", "")
            eng = item.get("english", "")
            conf = item.get("confidence", "medium")
            examples = item.get("examples", [])
            ex_str = "; ".join(
                f"{ex.get('target', ex.get('korean', ''))} ({ex.get('english', '')})"
                for ex in examples[:2]
            )
            # Escape pipes in content
            text = text.replace("|", "\\|")
            eng = eng.replace("|", "\\|")
            ex_str = ex_str.replace("|", "\\|")
            lines.append(f"| {text} | {eng} | {conf} | {ex_str} |")

        lines.append("")

        # Add correction details if any
        corrections = [i for i in items if i.get("type") == "correction"]
        if corrections:
            lines.append("### Correction Details")
            lines.append("")
            for item in corrections:
                corr = item.get("correction_details", {})
                if corr:
                    text = item.get("target_text", "") or item.get("korean", "")
                    lines.append(f"- **{text}**")
                    lines.append(f"  - Incorrect: {corr.get('incorrect', '')}")
                    lines.append(f"  - Correct: {corr.get('correct', '')}")
                    lines.append(f"  - Why: {corr.get('explanation', '')}")
            lines.append("")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    stats["success"] = len(filtered)
    print(f"[markdown] Written {len(filtered)} items to {md_path}")
    _print_stats(stats)
    return stats


# ---------------------------------------------------------------------------
# Anki CSV output
# ---------------------------------------------------------------------------

def send_to_anki(analysis_path: Path, output_dir: Path,
                 target_language: str = "Korean",
                 min_confidence: str = "medium") -> dict:
    """Write analysis results to Anki-importable CSV."""
    analysis = load_analysis(analysis_path)
    session_date = analysis.get("session_date", datetime.now().strftime("%Y-%m-%d"))
    materials = analysis.get("learning_materials", [])

    filtered, stats = filter_materials(materials, set(), min_confidence, skip_duplicates=False)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / f"anki_{session_date}.csv"

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter="\t")
        # Anki expects tab-separated: Front, Back, Tags
        for item in filtered:
            text = item.get("target_text", "") or item.get("korean", "")
            eng = item.get("english", "")
            item_type = item.get("type", "vocabulary")
            examples = item.get("examples", [])

            # Front: target language text
            front = text

            # Back: English + examples + notes
            back_parts = [eng]
            for ex in examples[:2]:
                t = ex.get("target", ex.get("korean", ""))
                e = ex.get("english", "")
                if t and e:
                    back_parts.append(f"{t} = {e}")

            if item.get("type") == "correction":
                corr = item.get("correction_details", {})
                if corr.get("explanation"):
                    back_parts.append(f"Note: {corr['explanation']}")

            back = "<br>".join(back_parts)
            tags = f"{target_language.lower()} {item_type} {session_date}"

            writer.writerow([front, back, tags])

    stats["success"] = len(filtered)
    print(f"[anki] Written {len(filtered)} cards to {csv_path}")
    _print_stats(stats)
    return stats


# ---------------------------------------------------------------------------
# Obsidian output
# ---------------------------------------------------------------------------

def send_to_obsidian(analysis_path: Path, vault_dir: Path,
                     target_language: str = "Korean",
                     min_confidence: str = "medium") -> dict:
    """
    Write analysis results to an Obsidian vault as individual notes.

    Creates one note per item with YAML frontmatter, tags, and wikilinks.
    Also creates/appends to a session index note.
    """
    analysis = load_analysis(analysis_path)
    session_date = analysis.get("session_date", datetime.now().strftime("%Y-%m-%d"))
    materials = analysis.get("learning_materials", [])

    filtered, stats = filter_materials(materials, set(), min_confidence, skip_duplicates=False)

    vault_dir = Path(vault_dir)
    lang_lower = target_language.lower()

    # Create folder structure inside vault
    lessons_dir = vault_dir / f"{target_language} Lessons"
    vocab_dir = lessons_dir / "Vocabulary"
    phrases_dir = lessons_dir / "Phrases"
    grammar_dir = lessons_dir / "Grammar"
    corrections_dir = lessons_dir / "Corrections"

    type_dirs = {
        "vocabulary": vocab_dir,
        "phrase": phrases_dir,
        "grammar": grammar_dir,
        "correction": corrections_dir,
    }
    for d in type_dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    created_files = []

    for item in filtered:
        item_type = item.get("type", "vocabulary")
        target_text = item.get("target_text", "") or item.get("korean", "")
        english_text = item.get("english", "")
        conf = item.get("confidence", "medium")
        category = item.get("category", "")
        context = item.get("context_from_class", "")
        notes = item.get("notes", "")
        examples = item.get("examples", [])

        # Sanitize filename (remove chars invalid in filenames)
        safe_name = target_text.replace("/", "-").replace("\\", "-").replace(":", "-")
        safe_name = safe_name[:80]  # Keep filenames reasonable

        out_dir = type_dirs.get(item_type, vocab_dir)
        note_path = out_dir / f"{safe_name}.md"

        # Skip if file already exists (deduplication)
        if note_path.exists():
            stats["duplicates_skipped"] = stats.get("duplicates_skipped", 0) + 1
            continue

        # Build YAML frontmatter
        tags = [lang_lower, item_type]
        if category:
            tags.append(category)

        lines = [
            "---",
            f"target_text: \"{target_text}\"",
            f"english: \"{english_text}\"",
            f"type: {item_type}",
            f"confidence: {conf}",
            f"session_date: {session_date}",
            f"language: {target_language}",
            f"status: to-review",
            f"tags: [{', '.join(tags)}]",
            "---",
            "",
            f"# {target_text}",
            "",
            f"**English:** {english_text}",
            f"**Type:** {TYPE_MAP.get(item_type, item_type)}",
            f"**Confidence:** {conf}",
            f"**Learned:** [[{session_date}]]",
            "",
        ]

        if context:
            lines.extend([f"> From class: {context}", ""])

        if examples:
            lines.append("## Examples")
            lines.append("")
            for ex in examples:
                t = ex.get("target", ex.get("korean", ""))
                e = ex.get("english", "")
                if t and e:
                    lines.append(f"- {t}")
                    lines.append(f"  - {e}")
            lines.append("")

        if item.get("type") == "correction":
            corr = item.get("correction_details", {})
            if corr:
                lines.append("## Correction")
                lines.append("")
                lines.append(f"- **Incorrect:** {corr.get('incorrect', '')}")
                lines.append(f"- **Correct:** {corr.get('correct', '')}")
                if corr.get("explanation"):
                    lines.append(f"- **Why:** {corr['explanation']}")
                lines.append("")

        if notes:
            lines.extend(["## Notes", "", notes, ""])

        with open(note_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        created_files.append(note_path.name)
        stats["success"] += 1

    # Create/update session index note
    index_path = lessons_dir / f"Session {session_date}.md"
    index_lines = [
        "---",
        f"date: {session_date}",
        f"language: {target_language}",
        f"items_count: {len(filtered)}",
        f"tags: [{lang_lower}, session]",
        "---",
        "",
        f"# {target_language} Lesson - {session_date}",
        "",
        f"**Items extracted:** {stats['success']}",
        "",
    ]

    # Group by type for the index
    groups = {}
    for item in filtered:
        t = item.get("type", "vocabulary")
        groups.setdefault(t, []).append(item)

    for type_key, type_label in TYPE_MAP.items():
        items = groups.get(type_key, [])
        if not items:
            continue
        index_lines.append(f"## {type_label} ({len(items)})")
        index_lines.append("")
        for item in items:
            text = item.get("target_text", "") or item.get("korean", "")
            eng = item.get("english", "")
            safe = text.replace("/", "-").replace("\\", "-").replace(":", "-")[:80]
            index_lines.append(f"- [[{safe}]] — {eng}")
        index_lines.append("")

    with open(index_path, "w", encoding="utf-8") as f:
        f.write("\n".join(index_lines))

    print(f"[obsidian] Created {stats['success']} notes in {lessons_dir}")
    print(f"[obsidian] Session index: {index_path.name}")
    _print_stats(stats)
    return stats


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def send_to_output(analysis_path: Path, config: dict) -> dict:
    """Route output to the correct destination based on config."""
    dest = config.get("output", {}).get("destination", "markdown")
    target_language = config.get("target_language", "Korean")
    min_confidence = config.get("output", {}).get("min_confidence", "medium")

    if dest == "notion":
        notion_token = config.get("_secrets", {}).get("notion_token", "")
        database_id = config.get("output", {}).get("notion_database_id", "")
        if not notion_token or not database_id:
            print("[error] Notion token or database ID not configured")
            return {"success": 0, "failed": 0, "errors": ["missing notion config"]}
        return send_to_notion(
            analysis_path, notion_token, database_id,
            target_language=target_language,
            min_confidence=min_confidence,
        )
    elif dest == "obsidian":
        vault_dir = config.get("output", {}).get("obsidian_vault_dir", "output/obsidian")
        return send_to_obsidian(
            analysis_path, Path(vault_dir),
            target_language=target_language,
            min_confidence=min_confidence,
        )
    elif dest == "anki":
        anki_dir = config.get("output", {}).get("anki_dir", "output/anki")
        return send_to_anki(
            analysis_path, Path(anki_dir),
            target_language=target_language,
            min_confidence=min_confidence,
        )
    else:  # markdown (default)
        md_dir = config.get("output", {}).get("markdown_dir", "output/markdown")
        return send_to_markdown(
            analysis_path, Path(md_dir),
            target_language=target_language,
            min_confidence=min_confidence,
        )


def _print_stats(stats: dict):
    """Print summary statistics."""
    print(f"\n[results]")
    print(f"  Analyzed: {stats['total']} items")
    if stats.get("duplicates_skipped", 0) > 0:
        print(f"  Skipped duplicates: {stats['duplicates_skipped']}")
    if stats.get("low_quality_skipped", 0) > 0:
        print(f"  Filtered low-quality: {stats['low_quality_skipped']}")
    print(f"  Sent: {stats['filtered']}")
    print(f"  Success: {stats['success']}/{stats['filtered']}")
    if stats["failed"] > 0:
        print(f"  Failed: {stats['failed']}/{stats['filtered']}")
    if stats["errors"]:
        for err in stats["errors"][:5]:
            print(f"    - {err}")
