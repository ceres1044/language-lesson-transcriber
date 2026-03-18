#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Onboarding: Interactive setup for Language Lesson Transcriber
=============================================================
Collects user preferences and creates config.json, .env, and prompt_template.md

Usage:
    python onboarding.py
"""

import json
import os
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parent

# Whisper language codes for common languages
WHISPER_LANGUAGE_CODES = {
    "korean": "ko",
    "japanese": "ja",
    "mandarin": "zh",
    "chinese": "zh",
    "cantonese": "zh",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "italian": "it",
    "portuguese": "pt",
    "russian": "ru",
    "arabic": "ar",
    "hindi": "hi",
    "thai": "th",
    "vietnamese": "vi",
    "indonesian": "id",
    "malay": "ms",
    "turkish": "tr",
    "polish": "pl",
    "dutch": "nl",
    "swedish": "sv",
    "czech": "cs",
    "greek": "el",
    "hebrew": "he",
    "persian": "fa",
    "tagalog": "tl",
    "ukrainian": "uk",
}


def ask(prompt: str, default: str = "") -> str:
    if default:
        result = input(f"{prompt} [{default}]: ").strip()
        return result or default
    while True:
        result = input(f"{prompt}: ").strip()
        if result:
            return result
        print("  (required)")


def ask_choice(prompt: str, choices: list, default: str = "") -> str:
    choices_str = "/".join(choices)
    while True:
        if default:
            result = input(f"{prompt} ({choices_str}) [{default}]: ").strip().lower()
            result = result or default
        else:
            result = input(f"{prompt} ({choices_str}): ").strip().lower()
        if result in [c.lower() for c in choices]:
            return result
        print(f"  Please choose one of: {choices_str}")


def ask_yn(prompt: str, default: bool = False) -> bool:
    d = "Y/n" if default else "y/N"
    result = input(f"{prompt} ({d}): ").strip().lower()
    if not result:
        return default
    return result in ("y", "yes")


def main():
    print("=" * 60)
    print("  Language Lesson Transcriber - Setup")
    print("=" * 60)
    print()
    print("This will create config.json, .env, and prompt_template.md")
    print("You can re-run this anytime to change settings.\n")

    # 1. Target language
    print("--- Target Language ---")
    language = ask("What language are you learning? (e.g., Korean, Japanese, Spanish)")
    lang_lower = language.lower()
    whisper_code = WHISPER_LANGUAGE_CODES.get(lang_lower, "")
    if not whisper_code:
        whisper_code = ask(
            f"Whisper language code for {language} (see https://en.wikipedia.org/wiki/List_of_ISO_639-1_codes)"
        )
    else:
        print(f"  Whisper language code: {whisper_code}")

    # 2. Participants
    print("\n--- Class Participants ---")
    teacher = ask("Teacher's name", "Teacher")
    student = ask("Your name (the student)")

    # 3. Input source
    print("\n--- Recording Input ---")
    input_type = ask_choice("Are your recordings video or audio?", ["video", "audio"], "video")

    exts_default = ".mp4,.mov,.m4v" if input_type == "video" else ".mp3,.wav,.m4a"
    exts_str = ask(f"File extensions to look for", exts_default)
    file_extensions = [e.strip() for e in exts_str.split(",")]

    source_dir = ask("Where are your recordings saved? (full path or ~ for home)")
    source_dir = os.path.expanduser(source_dir)

    print(f"\n  The skill needs to extract lesson dates from filenames.")
    print(f"  Common patterns:")
    print(f"    1) {language}_Class_MM_DD_YYYY.mp4  (custom/Apps Script)")
    print(f"    2) GMT20260317-140000_Recording.mp4  (Zoom)")
    print(f"    3) 2026-03-17_lesson.mp3  (ISO date prefix)")
    print(f"    4) Other / I'll name them myself")

    date_choice = ask_choice("Which pattern matches your files?", ["1", "2", "3", "4"], "1")
    if date_choice == "1":
        prefix = ask("What comes before the date? (e.g., Korean_Class_)", f"{language}_Class_")
        date_regex = r"(?P<month>\d{2})_(?P<day>\d{2})_(?P<year>\d{4})"
        filename_pattern = f"{prefix}MM_DD_YYYY"
    elif date_choice == "2":
        date_regex = r"GMT(?P<year>\d{4})(?P<month>\d{2})(?P<day>\d{2})"
        filename_pattern = "GMT{YYYYMMDD}-{HHMMSS}_Recording"
    elif date_choice == "3":
        date_regex = r"(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})"
        filename_pattern = "YYYY-MM-DD_*"
    else:
        print("  You can set a custom regex in config.json later.")
        print("  The regex must have named groups: year, month, day")
        date_regex = ask("Date regex (or press enter to skip)", "")
        filename_pattern = "custom"

    # 4. LLM Provider for analysis
    print("\n--- Analysis LLM ---")
    print("  Which LLM should analyze your transcripts?")
    print("    anthropic        - Claude (Sonnet 4 recommended)")
    print("    openai           - GPT-4o or other OpenAI models")
    print("    openai_compatible - Any OpenAI-compatible API")
    print("                       (Groq, Together, Ollama, LM Studio, etc.)")
    llm_provider = ask_choice(
        "LLM provider",
        ["anthropic", "openai", "openai_compatible"],
        "anthropic",
    )

    llm_model = ""
    llm_base_url = None
    llm_api_key_env = ""
    llm_max_tokens = 16000
    llm_temperature = 0.3

    if llm_provider == "anthropic":
        llm_model = ask("Model ID", "claude-sonnet-4-20250514")
        llm_api_key_env = "ANTHROPIC_API_KEY"
    elif llm_provider == "openai":
        llm_model = ask("Model ID", "gpt-4o")
        llm_api_key_env = "OPENAI_API_KEY"
        print("  (OpenAI key is shared with Whisper — no extra key needed)")
    elif llm_provider == "openai_compatible":
        llm_model = ask("Model ID (e.g., llama-3.3-70b, mixtral-8x7b)")
        llm_base_url = ask("API base URL (e.g., https://api.groq.com/openai/v1)")
        llm_api_key_env = ask("Env variable name for API key", "LLM_API_KEY")

    custom_tokens = ask(f"Max output tokens for analysis", str(llm_max_tokens))
    llm_max_tokens = int(custom_tokens)

    # 5. Prompt customization
    print("\n--- Analysis Prompt ---")
    print("  The prompt tells the LLM what to extract from your transcript.")
    print("  A default prompt extracts: vocabulary, phrases, grammar, corrections")
    print("  with 2 example sentences each and confidence scoring.")
    print()
    print("  You can:")
    print("    1) Use the default prompt as-is (recommended to start)")
    print("    2) Review and edit the default prompt before saving")
    print("    3) Write your own prompt from scratch")

    prompt_choice = ask_choice("Prompt setup", ["1", "2", "3"], "1")

    # We'll import the default template
    sys.path.insert(0, str(_SCRIPT_DIR))
    from claude_analyzer import get_default_prompt_template
    default_template = get_default_prompt_template()

    prompt_template_path = _PROJECT_ROOT / "prompt_template.md"

    if prompt_choice == "1":
        # Save default as-is
        with open(prompt_template_path, "w", encoding="utf-8") as f:
            f.write(default_template)
        print(f"  Saved default prompt to: prompt_template.md")
        print(f"  You can edit this file anytime to change what gets extracted.")
    elif prompt_choice == "2":
        # Save default, tell user to edit
        with open(prompt_template_path, "w", encoding="utf-8") as f:
            f.write(default_template)
        print(f"\n  Default prompt saved to: {prompt_template_path}")
        print(f"  Open this file in your editor and customize it.")
        print(f"  Template variables you can use:")
        print(f"    {{target_language}} — the language name")
        print(f"    {{teacher_name}}    — teacher's name")
        print(f"    {{student_name}}    — student's name")
        print(f"    {{session_date}}    — lesson date")
        print(f"    {{transcript}}      — the full transcript text")
        print()
        print(f"  Common customizations:")
        print(f"    - Add/remove extraction categories (e.g., add 'cultural notes')")
        print(f"    - Change number of example sentences (default: 2)")
        print(f"    - Add native language translations alongside English")
        print(f"    - Focus on specific skill areas (speaking vs reading)")
        print(f"    - Add difficulty level tagging")
        input("\n  Press Enter when you're done editing (or edit later)...")
    elif prompt_choice == "3":
        print(f"\n  Write your custom prompt. It MUST:")
        print(f"    - Accept these template variables: {{target_language}}, {{teacher_name}},")
        print(f"      {{student_name}}, {{session_date}}, {{transcript}}")
        print(f"    - Return valid JSON with a 'learning_materials' array")
        print(f"    - Each item needs at least: target_text, english, type, confidence")
        print()
        print(f"  The default prompt has been saved to prompt_template.md")
        print(f"  as a reference. Replace its contents with your custom prompt.")
        with open(prompt_template_path, "w", encoding="utf-8") as f:
            f.write(default_template)
        input("\n  Press Enter when you're done writing your prompt...")

    # 6. Output
    print("\n--- Output Destination ---")
    print("  Where should your study notes go?")
    print("    notion   - Notion database (structured, searchable, reviewable)")
    print("    obsidian - Obsidian vault (individual notes with tags + wikilinks)")
    print("    markdown - Markdown files (simple, one file per session)")
    print("    anki     - Anki CSV (spaced repetition flashcards)")
    destination = ask_choice(
        "Output destination",
        ["notion", "obsidian", "markdown", "anki"],
        "notion",
    )

    notion_db_id = ""
    obsidian_vault_dir = ""
    markdown_dir = "output/markdown"
    anki_dir = "output/anki"
    min_confidence = "medium"

    if destination == "notion":
        notion_db_id = ask("Notion database ID (from the database URL)")
        print("  Tip: The database ID is the long string in your Notion URL")
        print("  https://notion.so/{DATABASE_ID}?v=...")
    elif destination == "obsidian":
        obsidian_vault_dir = ask(
            "Path to your Obsidian vault",
            "~/Documents/Obsidian Vault"
        )
        obsidian_vault_dir = os.path.expanduser(obsidian_vault_dir)
        print(f"  Notes will be created in: {obsidian_vault_dir}/{language} Lessons/")
        print(f"  Organized into: Vocabulary/, Phrases/, Grammar/, Corrections/")
    elif destination == "markdown":
        markdown_dir = ask("Output directory for Markdown files", "output/markdown")
    elif destination == "anki":
        anki_dir = ask("Output directory for Anki CSV files", "output/anki")

    min_confidence = ask_choice(
        "Minimum confidence level for items",
        ["high", "medium", "low"],
        "medium",
    )

    # 7. API Keys
    print("\n--- API Keys ---")
    print("  These are stored in .env (gitignored, never in config.json)")

    openai_key = ask("OpenAI API key (for Whisper transcription)")

    anthropic_key = ""
    llm_extra_key = ""
    if llm_provider == "anthropic":
        anthropic_key = ask("Anthropic API key (for Claude analysis)")
    elif llm_provider == "openai":
        print("  (Using same OpenAI key for analysis)")
    elif llm_provider == "openai_compatible":
        llm_extra_key = ask(f"{llm_api_key_env} (API key for {llm_provider})")

    notion_token = ""
    if destination == "notion":
        notion_token = ask("Notion API token")

    # 8. Cleanup preferences
    print("\n--- File Cleanup ---")
    print("  After processing, which intermediate files should be kept?")
    print("    recommended - Remove audio, keep transcripts + analysis JSON")
    print("    keep_all    - Keep everything")
    print("    minimal     - Remove everything except final output")
    cleanup_mode = ask_choice(
        "Cleanup mode", ["recommended", "keep_all", "minimal"], "recommended"
    )

    # 9. Auto-fetch
    print("\n--- Auto-Fetch (Optional) ---")
    auto_fetch_enabled = ask_yn("Enable automatic detection of new recordings?", False)
    check_interval = None
    if auto_fetch_enabled:
        interval_str = ask("Check interval in minutes", "60")
        check_interval = int(interval_str)

    # Build config
    analysis_config = {
        "provider": llm_provider,
        "model": llm_model,
        "max_tokens": llm_max_tokens,
        "temperature": llm_temperature,
        "api_key_env": llm_api_key_env,
    }
    if llm_base_url:
        analysis_config["base_url"] = llm_base_url

    config = {
        "target_language": language,
        "whisper_language_code": whisper_code,
        "teacher_name": teacher,
        "student_name": student,
        "input": {
            "source_dir": source_dir,
            "file_extensions": file_extensions,
            "input_type": input_type,
            "filename_date_pattern": filename_pattern,
            "date_regex": date_regex,
        },
        "analysis": analysis_config,
        "output": {
            "destination": destination,
            "notion_database_id": notion_db_id,
            "obsidian_vault_dir": obsidian_vault_dir,
            "markdown_dir": markdown_dir,
            "anki_dir": anki_dir,
            "min_confidence": min_confidence,
        },
        "cleanup": {
            "mode": cleanup_mode,
            "remove_full_audio": cleanup_mode in ("recommended", "minimal"),
            "remove_audio_chunks": cleanup_mode in ("recommended", "minimal"),
            "keep_transcript_json": cleanup_mode != "minimal",
            "keep_analysis_json": cleanup_mode != "minimal",
        },
        "auto_fetch": {
            "enabled": auto_fetch_enabled,
            "check_interval_minutes": check_interval,
        },
    }

    # Write config.json
    config_path = _PROJECT_ROOT / "config.json"
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    print(f"\n[ok] Config saved: {config_path}")

    # Write .env
    env_path = _PROJECT_ROOT / ".env"
    env_lines = [
        "# Language Lesson Transcriber - API Keys",
        f"# Generated by onboarding on {__import__('datetime').datetime.now().strftime('%Y-%m-%d')}",
        "",
        "# OpenAI (Whisper transcription)",
        f"OPENAI_API_KEY={openai_key}",
        "",
    ]
    if anthropic_key:
        env_lines.extend([
            "# Anthropic (Claude analysis)",
            f"ANTHROPIC_API_KEY={anthropic_key}",
            "",
        ])
    if llm_extra_key:
        env_lines.extend([
            f"# LLM provider ({llm_provider})",
            f"{llm_api_key_env}={llm_extra_key}",
            "",
        ])
    if notion_token:
        env_lines.extend([
            "# Notion",
            f"NOTION_TOKEN={notion_token}",
            f"NOTION_DATABASE_ID={notion_db_id}",
            "",
        ])
    env_lines.extend([
        "# Class info (also in config.json)",
        f"TEACHER_NAME={teacher}",
        f"STUDENT_NAME={student}",
        f"TARGET_LANGUAGE={language}",
        f"WHISPER_LANGUAGE_CODE={whisper_code}",
    ])

    with open(env_path, "w", encoding="utf-8") as f:
        f.write("\n".join(env_lines) + "\n")
    print(f"[ok] Env saved: {env_path}")

    # Write .gitignore if not exists
    gitignore_path = _PROJECT_ROOT / ".gitignore"
    if not gitignore_path.exists():
        gitignore_content = ".env\n.venv/\noutput/\nrecordings/\n__pycache__/\n*.pyc\n"
        with open(gitignore_path, "w") as f:
            f.write(gitignore_content)
        print(f"[ok] Created .gitignore")

    # Summary
    print(f"\n{'=' * 60}")
    print(f"  Setup Complete!")
    print(f"{'=' * 60}")
    print(f"\n  Language: {language} ({whisper_code})")
    print(f"  Teacher: {teacher}, Student: {student}")
    print(f"  Input: {input_type} files from {source_dir}")
    print(f"  Analysis: {llm_provider} / {llm_model}")
    print(f"  Prompt: prompt_template.md (editable)")
    print(f"  Output: {destination}")
    print(f"  Cleanup: {cleanup_mode}")
    if auto_fetch_enabled:
        print(f"  Auto-fetch: every {check_interval} minutes")
    print(f"\n  Next steps:")
    print(f"    1. Test with a recording:")
    print(f"       python scripts/main_processor.py path/to/your/recording.{file_extensions[0].lstrip('.')}")
    if prompt_choice in ("2", "3"):
        print(f"    2. Edit prompt_template.md to fine-tune extraction")
    if auto_fetch_enabled:
        print(f"    {'3' if prompt_choice in ('2','3') else '2'}. Install scheduler:")
        print(f"       python scripts/auto_fetch.py --install-scheduler")
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[cancelled] Setup cancelled")
        sys.exit(1)
