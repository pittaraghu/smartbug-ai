import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent / ".env")

logger = logging.getLogger(__name__)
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

    for model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b"):
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are a careful software debugging assistant."},
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
            )
            break
        except Exception as error:
            logger.error("Groq call failed for model %s: %s", model, str(error))
    else:
        return _fallback_response(error_log, "the Groq analysis request failed")

    try:
        content = completion.choices[0].message.content or "{}"
        analysis = json.loads(content)
        keys = ("explanation", "root_cause", "code_fix")
        if not all(isinstance(analysis.get(key), str) for key in keys):
            raise ValueError("The AI response did not contain all required string fields")
        return {key: analysis[key] for key in keys}
    except Exception as error:
        logger.error("Groq response processing failed: %s", str(error))
        return _fallback_response(error_log, "the Groq analysis request failed")


def generate_fixed_html(file_content: str, error_message: str, suggested_fix: str) -> str:
    if client is None:
        raise RuntimeError("GROQ_API_KEY is missing or is still a placeholder")

    prompt = f"""Return ONLY the complete fixed HTML file.
Do not include markdown fences or any explanation.
Preserve the existing page structure and behavior unless the fix requires a change.

Browser error:
{error_message or "No browser error details were captured."}

AI suggested fix:
{suggested_fix or "No suggested fix was provided."}

Current HTML file:
{file_content}
"""

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {
                    "role": "system",
                    "content": "You patch HTML files. Return only the complete HTML document.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        fixed_html = completion.choices[0].message.content
        if not isinstance(fixed_html, str) or not fixed_html.strip():
            raise ValueError("Groq returned an empty HTML response")
        return fixed_html.strip()
    except Exception as error:
        logger.error("Groq HTML fix request failed: %s", str(error))
        raise RuntimeError("The Groq HTML fix request failed") from error
