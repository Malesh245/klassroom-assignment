from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger(__name__)

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
REQUEST_TIMEOUT_SECONDS = 10.0

_PLACEHOLDER_KEYS = {"", "your_groq_api_key_here", "your_api_key_here"}

_BOTTLENECK_ACTIONS = {
    "cpu_percent": "Check for background processes or heavy applications consuming high CPU cycles.",
    "memory_percent": "Inspect memory-intensive processes and close unused applications or services.",
    "disk_percent": "Free up disk space by removing temporary files, logs, or unused data.",
}


def _get_api_key() -> Optional[str]:
    """Return a configured Groq API key, or None if missing/placeholder."""
    api_key = (os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY") or "").strip()
    if api_key in _PLACEHOLDER_KEYS:
        return None
    return api_key


def _build_diagnostic_prompt(metrics: Dict[str, float], status: str) -> str:
    """Build a structured prompt asking Groq for a concise summary and recommendation."""
    return (
        "Analyze the following server health metrics and overall status.\n"
        f"- Status: {status}\n"
        f"- CPU Utilization: {metrics['cpu_percent']}%\n"
        f"- Memory Utilization: {metrics['memory_percent']}%\n"
        f"- Disk Utilization: {metrics['disk_percent']}%\n\n"
        "Respond with a valid JSON object containing exactly two string keys:\n"
        '1. "summary": A 1-2 sentence plain-English summary of the system\'s current state.\n'
        '2. "recommendation": One practical recommendation to optimize or fix bottlenecks '
        "(or confirm that no action is needed if the status is HEALTHY)."
    )


def _build_fallback_analysis(
    metrics: Dict[str, float], status: str, reason: str
) -> Dict[str, str]:
    """Return a deterministic diagnostic message when the LLM API cannot be reached."""
    summary = (
        f"AI analysis unavailable ({reason}). "
        f"System status is {status} with CPU at {metrics['cpu_percent']}%, "
        f"memory at {metrics['memory_percent']}%, and disk at {metrics['disk_percent']}%."
    )

    if status == "HEALTHY":
        recommendation = "All system resources are within normal limits; no action is needed."
    else:
        highest_metric = max(metrics, key=lambda name: metrics[name])
        recommendation = _BOTTLENECK_ACTIONS[highest_metric]

    return {
        "summary": summary,
        "recommendation": recommendation,
    }


def _parse_groq_response(payload: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Extract and validate summary and recommendation fields from Groq's JSON reply."""
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return None

    content = choices[0].get("message", {}).get("content")
    if not isinstance(content, str) or not content.strip():
        return None

    parsed = json.loads(content)
    if not isinstance(parsed, dict):
        return None

    summary = parsed.get("summary")
    recommendation = parsed.get("recommendation")
    if not isinstance(summary, str) or not isinstance(recommendation, str):
        return None

    summary = summary.strip()
    recommendation = recommendation.strip()
    if not summary or not recommendation:
        return None

    return {
        "summary": summary,
        "recommendation": recommendation,
    }


def generate_ai_analysis(metrics: Dict[str, float], status: str) -> Dict[str, str]:
    """Call Groq's Chat Completions API for diagnostics, falling back gracefully on failure."""
    api_key = _get_api_key()
    if not api_key:
        logger.warning("Groq API key missing; returning fallback analysis.")
        return _build_fallback_analysis(metrics, status, "API key is missing")

    model = (os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL).strip()
    request_body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a concise server reliability assistant. "
                    "Always respond strictly in valid JSON."
                ),
            },
            {
                "role": "user",
                "content": _build_diagnostic_prompt(metrics, status),
            },
        ],
        "temperature": 0.2,
        "max_tokens": 250,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        response = httpx.post(
            GROQ_API_URL,
            headers=headers,
            json=request_body,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        analysis = _parse_groq_response(response.json())
        if analysis is None:
            logger.warning("Groq returned an unexpected JSON shape; using fallback.")
            return _build_fallback_analysis(metrics, status, "unexpected LLM output")
        return analysis
    except httpx.TimeoutException:
        logger.warning("Groq API request timed out; returning fallback analysis.")
        return _build_fallback_analysis(metrics, status, "LLM request timed out")
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Groq API returned HTTP %s; returning fallback analysis.",
            exc.response.status_code,
        )
        return _build_fallback_analysis(
            metrics, status, f"LLM HTTP {exc.response.status_code}"
        )
    except (httpx.RequestError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Groq API call failed (%s); returning fallback analysis.", type(exc).__name__)
        return _build_fallback_analysis(metrics, status, "LLM service error")
