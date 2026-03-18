#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM Analyzer for Language Lessons
===================================
Extracts vocabulary, phrases, grammar, and corrections from lesson transcripts.
Model-agnostic: works with Anthropic (Claude), OpenAI (GPT), or any
OpenAI-compatible API (Groq, Together, Ollama, LM Studio, etc.).
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional


# ---------------------------------------------------------------------------
# Prompt template management
# ---------------------------------------------------------------------------

def get_default_prompt_template() -> str:
    """
    Returns the default extraction prompt template.
    Users can customize this during onboarding and save to prompt_template.md.

    Template variables (replaced at runtime):
      {target_language}, {teacher_name}, {student_name},
      {session_date}, {transcript}
    """
    return r"""You are analyzing a {target_language} language learning conversation between:
- **{teacher_name}** (teacher): Speaks fluently, teaches, corrects mistakes
- **{student_name}** (student): Learning {target_language}, makes mistakes, asks questions

SESSION DATE: {session_date}

TRANSCRIPT:
{transcript}

---

YOUR TASK: Extract EVERY piece of {target_language} language content that {student_name} should learn.

## EXTRACTION RULES (AGGRESSIVE):

### 1. VOCABULARY (Individual words)
Extract EVERY {target_language} word that:
- Teacher explicitly teaches
- Student doesn't know or uses incorrectly
- Appears in corrections
- Is interesting or useful for daily conversation

For each word provide:
- The word in its native script
- English meaning
- Part of speech (noun/verb/adjective/adverb)
- 2 NEW daily usage example sentences (CREATE these - NOT from the transcript)
  * Examples must be realistic daily conversation scenarios
  * Keep examples simple and practical

### 2. PHRASES & EXPRESSIONS (Multi-word)
Extract EVERY phrase/expression that:
- Teacher teaches as a complete unit
- Is a common daily expression
- Is an idiomatic phrase
- Would be useful in conversation

For each phrase provide:
- The phrase in its native script
- English meaning
- Usage context (when/how to use it)
- 2 NEW daily usage example sentences (CREATE these)

### 3. GRAMMAR PATTERNS
Extract EVERY grammar pattern that:
- Teacher explains
- Appears in corrections
- Is a sentence ending, connector, or grammatical marker

For each pattern provide:
- Pattern structure in native script
- English explanation
- When to use it
- 2 NEW daily usage example sentences (CREATE these)

### 4. TEACHER CORRECTIONS (CRITICAL!)
Extract EVERY time teacher corrects student:
- What {student_name} said (incorrect)
- What {teacher_name} corrected it to (correct)
- What type it is: vocabulary/phrase/grammar/pronunciation
- English explanation of the correction
- 2 NEW example sentences showing CORRECT usage (CREATE these)

## EXAMPLE SENTENCE REQUIREMENTS:
- Must be NEW (not from transcript)
- Must be daily conversation scenarios
- Keep it simple and natural
- Show practical usage
- Both {target_language} and English

## OUTPUT FORMAT (JSON ONLY):

{{
  "session_date": "{session_date}",
  "target_language": "{target_language}",
  "total_items_extracted": 0,
  "learning_materials": [
    {{
      "target_text": "Text in target language",
      "english": "English translation",
      "type": "vocabulary|phrase|grammar|correction",
      "category": "noun|verb|adjective|daily_expression|sentence_pattern|etc",
      "context_from_class": "Brief note about how this appeared in class",
      "examples": [
        {{"target": "example sentence 1 in {target_language}", "english": "translation 1"}},
        {{"target": "example sentence 2 in {target_language}", "english": "translation 2"}}
      ],
      "correction_details": {{
        "incorrect": "What student said (if this is a correction)",
        "correct": "What teacher corrected to",
        "explanation": "Why the correction was needed"
      }},
      "confidence": "high|medium|low",
      "notes": "Additional helpful information"
    }}
  ],
  "statistics": {{
    "vocabulary_count": 0,
    "phrase_count": 0,
    "grammar_count": 0,
    "correction_count": 0
  }}
}}

## CRITICAL RULES:
- Extract EVERYTHING - be comprehensive, not selective
- Create 2 NEW example sentences for EVERY item
- All translations in ENGLISH
- Categorize corrections by type (vocabulary/phrase/grammar)
- Mark confidence: high (explicitly taught), medium (used clearly), low (ambiguous)
- NO session summary
- NO made-up content from transcript (examples must be NEW)

Analyze the transcript now and return ONLY valid JSON (no markdown, no other text).
"""


def load_prompt_template(config: dict) -> str:
    """
    Load the user's prompt template.
    Priority: config prompt_template_path > bundled prompt_template.md > default.
    """
    # Check config for custom path
    template_path = config.get("analysis", {}).get("prompt_template_path", "")
    if template_path:
        p = Path(template_path)
        if p.exists():
            return p.read_text(encoding="utf-8")

    # Check for prompt_template.md next to config or in project root
    for candidate in [
        Path(config.get("_config_dir", "")) / "prompt_template.md",
        Path(__file__).resolve().parent.parent / "prompt_template.md",
        Path(__file__).resolve().parent / "prompt_template.md",
    ]:
        if candidate.exists():
            return candidate.read_text(encoding="utf-8")

    return get_default_prompt_template()


def build_prompt(template: str, transcript: str, session_date: str,
                 target_language: str, teacher_name: str, student_name: str) -> str:
    """Fill in the prompt template with runtime values."""
    return template.format(
        target_language=target_language,
        teacher_name=teacher_name,
        student_name=student_name,
        session_date=session_date,
        transcript=transcript,
    )


# ---------------------------------------------------------------------------
# LLM provider abstraction
# ---------------------------------------------------------------------------

def _call_anthropic(prompt: str, api_key: str, model: str,
                    max_tokens: int, temperature: float) -> str:
    """Call Anthropic Claude API."""
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text.strip()


def _call_openai_compatible(prompt: str, api_key: str, model: str,
                            max_tokens: int, temperature: float,
                            base_url: Optional[str] = None) -> str:
    """
    Call any OpenAI-compatible API.
    Works with: OpenAI, Groq, Together, Ollama, LM Studio, vLLM, etc.
    """
    from openai import OpenAI
    kwargs = {"api_key": api_key}
    if base_url:
        kwargs["base_url"] = base_url
    client = OpenAI(**kwargs)
    response = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content.strip()


def call_llm(prompt: str, config: dict) -> str:
    """
    Route to the correct LLM provider based on config.

    config.analysis fields:
      provider:    "anthropic" | "openai" | "openai_compatible"
      model:       model ID string
      api_key_env: env var name holding the key (default per provider)
      base_url:    for openai_compatible providers
      max_tokens:  default 16000
      temperature: default 0.3
    """
    import os

    analysis_conf = config.get("analysis", {})
    provider = analysis_conf.get("provider", "anthropic")
    model = analysis_conf.get("model", "")
    max_tokens = analysis_conf.get("max_tokens", 16000)
    temperature = analysis_conf.get("temperature", 0.3)
    base_url = analysis_conf.get("base_url", None)

    # Resolve API key
    api_key_env = analysis_conf.get("api_key_env", "")
    if not api_key_env:
        api_key_env = {
            "anthropic": "ANTHROPIC_API_KEY",
            "openai": "OPENAI_API_KEY",
            "openai_compatible": "LLM_API_KEY",
        }.get(provider, "LLM_API_KEY")

    api_key = os.getenv(api_key_env, "") or config.get("_secrets", {}).get(
        api_key_env.lower(), ""
    )
    # Also check common secret names
    if not api_key:
        api_key = config.get("_secrets", {}).get("anthropic_api_key", "") if provider == "anthropic" else ""
    if not api_key:
        api_key = config.get("_secrets", {}).get("openai_api_key", "") if provider == "openai" else ""

    if not api_key:
        raise ValueError(
            f"No API key found for provider '{provider}'. "
            f"Set {api_key_env} in your .env file."
        )

    # Default models per provider
    if not model:
        model = {
            "anthropic": "claude-sonnet-4-20250514",
            "openai": "gpt-4o",
            "openai_compatible": "gpt-4o",
        }.get(provider, "gpt-4o")

    print(f"[info] LLM provider: {provider}, model: {model}")

    if provider == "anthropic":
        return _call_anthropic(prompt, api_key, model, max_tokens, temperature)
    else:
        return _call_openai_compatible(
            prompt, api_key, model, max_tokens, temperature, base_url
        )


# ---------------------------------------------------------------------------
# Main analysis function
# ---------------------------------------------------------------------------

def analyze_transcript(
    transcript: str,
    session_date: str,
    config: dict,
    target_language: str = "Korean",
    teacher_name: str = "Teacher",
    student_name: str = "Student",
    # Legacy param — ignored if config has analysis settings
    api_key: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Analyze a language lesson transcript with an LLM.

    Args:
        transcript: Full transcript text
        session_date: Date string (YYYY-MM-DD)
        config: Full config dict (used for provider/model/prompt settings)
        target_language: The language being learned
        teacher_name: Name of the teacher
        student_name: Name of the student
        api_key: Legacy — Anthropic key. Use config.analysis instead.

    Returns:
        Dict with extracted learning materials, or None on failure
    """
    # Build prompt from template
    template = load_prompt_template(config)
    prompt = build_prompt(
        template, transcript, session_date,
        target_language, teacher_name, student_name,
    )

    # Legacy support: if no analysis config, fall back to direct Anthropic call
    if not config.get("analysis") and api_key:
        config = dict(config)
        config["analysis"] = {"provider": "anthropic"}
        config.setdefault("_secrets", {})["anthropic_api_key"] = api_key

    try:
        content = call_llm(prompt, config)

        # Remove markdown code blocks if present
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()

        analysis = json.loads(content)

        if "learning_materials" not in analysis:
            raise ValueError("Missing learning_materials in analysis")

        analysis["total_items_extracted"] = len(analysis.get("learning_materials", []))

        return analysis

    except json.JSONDecodeError as e:
        print(f"[error] JSON parsing error: {e}")
        try:
            print(f"Response preview: {content[:500]}...")
        except Exception:
            pass
        return None
    except Exception as e:
        print(f"[error] Analysis error: {e}")
        return None


def save_analysis(analysis: Dict[str, Any], output_path: str) -> bool:
    """Save analysis to JSON file."""
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(analysis, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[error] Save error: {e}")
        return False
