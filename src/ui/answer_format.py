"""Turn raw model output into text that reads well as Markdown."""

import json
import re

FENCE_PATTERN = re.compile(r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n?```$", re.DOTALL)


def _strip_code_fence(text: str) -> str:
    match = FENCE_PATTERN.match(text.strip())
    return match.group(1).strip() if match else text


def _unwrap_json_answer(text: str) -> str:
    """If the model returned a JSON object with a final_answer key, use that value."""
    stripped = text.strip()
    if not stripped.startswith("{"):
        return text
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return text
    if isinstance(data, dict) and isinstance(data.get("final_answer"), str):
        return data["final_answer"]
    return text


def clean_final_answer(text: str) -> str:
    """Remove code fences and JSON wrapping so the answer displays as normal text."""
    if not text:
        return ""
    cleaned = _strip_code_fence(text)
    cleaned = _unwrap_json_answer(cleaned)
    return _strip_code_fence(cleaned).strip()
