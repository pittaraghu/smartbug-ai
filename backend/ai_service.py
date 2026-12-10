import json
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
_PLACEHOLDER_KEYS = {"your_groq_api_key_here", "your_groq_api_key"}

try:
    client = (
        Groq(api_key=GROQ_API_KEY)
        if GROQ_API_KEY and GROQ_API_KEY.lower() not in _PLACEHOLDER_KEYS
        else None
    )
except Exception:
    client = None


def _fallback_response(error_log: str, reason: str) -> dict:
    detail = error_log.strip() or "No browser error details were captured."
    return {
        "explanation": f"AI analysis is unavailable ({reason}). Captured error: {detail}",
        "root_cause": "No AI-generated root cause is available. Review the error log and stack trace.",
        "code_fix": "Configure a valid GROQ_API_KEY in backend/.env, then run analysis again.",
    }


def analyze_bug_with_ai(title: str, error_log: str, stack_trace: str = "") -> dict:
    if client is None:
        return _fallback_response(error_log, "GROQ_API_KEY is missing or is still a placeholder")

    prompt = f"""Analyze this software bug and return only a valid JSON object with exactly these string keys:
{{"explanation": "plain-English explanation", "root_cause": "exact technical root cause", "code_fix": "ready-to-use corrected code snippet"}}

Bug title: {title}
Error log:
{error_log}

Stack trace:
{stack_trace or "Not provided"}
"""

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a careful software debugging assistant."},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        content = completion.choices[0].message.content or "{}"
        analysis = json.loads(content)
        keys = ("explanation", "root_cause", "code_fix")
        if not all(isinstance(analysis.get(key), str) for key in keys):
            raise ValueError("The AI response did not contain all required string fields")
        return {key: analysis[key] for key in keys}
    except Exception:
        return _fallback_response(error_log, "the Groq analysis request failed")