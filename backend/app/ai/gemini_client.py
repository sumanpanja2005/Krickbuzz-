import asyncio
import logging
from typing import Optional

from app.core.config import settings

logger = logging.getLogger("krikbuzz.ai")


class GeminiClient:
    """
    Async wrapper around the Google Gemini API (`google.genai`) with:
    - strict timeouts
    - bounded retries with exponential backoff
    - safe fallback returning None on failure or missing API key
    """

    def __init__(self) -> None:
        self._client = None
        self._initialized = False

    def _ensure_client(self):
        if not settings.has_gemini:
            return None
        if not self._initialized:
            self._initialized = True
            try:
                from google import genai  # type: ignore

                self._client = genai.Client(api_key=settings.GEMINI_API_KEY)
            except Exception as exc:
                logger.warning("Failed to initialize Google Gemini client: %s", exc)
                self._client = None
        return self._client

    @property
    def is_configured(self) -> bool:
        return settings.has_gemini

    async def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
    ) -> Optional[str]:
        client = self._ensure_client()
        if client is None:
            return None

        req_timeout = timeout if timeout is not None else settings.GEMINI_TIMEOUT_SECONDS
        retries = max_retries if max_retries is not None else settings.GEMINI_MAX_RETRIES

        def _call_sync() -> Optional[str]:
            from google.genai import types  # type: ignore

            cfg = types.GenerateContentConfig(
                temperature=temperature,
                system_instruction=system_instruction,
                max_output_tokens=220,
            )
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=cfg,
            )
            text = getattr(response, "text", None)
            return text.strip() if text else None

        last_err: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                result = await asyncio.wait_for(
                    asyncio.to_thread(_call_sync),
                    timeout=req_timeout,
                )
                if result:
                    return result
                return None
            except asyncio.TimeoutError as exc:
                last_err = exc
                logger.warning(
                    "Gemini request timed out (attempt %d/%d, timeout=%.1fs)",
                    attempt + 1,
                    retries + 1,
                    req_timeout,
                )
            except Exception as exc:
                last_err = exc
                logger.warning(
                    "Gemini request failed (attempt %d/%d): %s",
                    attempt + 1,
                    retries + 1,
                    exc,
                )
            if attempt < retries:
                await asyncio.sleep(0.4 * (2 ** attempt))

        if last_err:
            logger.debug("Gemini exhausted retries: %s", last_err)
        return None


gemini_client = GeminiClient()
