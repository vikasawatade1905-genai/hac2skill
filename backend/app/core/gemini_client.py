"""Safe Gemini client wrapper with strict JSON parsing, timeout, and offline fallback."""

import asyncio
import json
from typing import Any, Dict, Optional, Type
from pydantic import BaseModel

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def propose_json(
    prompt: str,
    schema_model: Optional[Type[BaseModel]] = None,
    timeout_seconds: float = 6.0,
) -> Optional[Dict[str, Any]]:
    """
    Ask Gemini for a structured JSON proposal.
    Returns None if API key is absent, request times out, or JSON fails validation.
    """
    settings = get_settings()
    if not settings.ai_enabled:
        return None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        def _call() -> str:
            """Execute synchronous Gemini generate_content call inside a thread."""
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            )
            resp = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=config,
            )
            return resp.text or ""

        raw_text = await asyncio.wait_for(asyncio.to_thread(_call), timeout=timeout_seconds)
        if not raw_text.strip():
            logger.warning("Gemini returned empty response; degrading to deterministic fallback.")
            return None

        parsed = json.loads(raw_text)
        if schema_model is not None:
            validated = schema_model.model_validate(parsed)
            return validated.model_dump()
        if isinstance(parsed, dict):
            return parsed
        logger.warning("Gemini output was not a JSON object; falling back.")
        return None
    except Exception as exc:
        logger.warning("Gemini proposal failed (%s); falling back to deterministic logic.", exc)
        return None
