import json
import re
from typing import Tuple

from app.ai.gemini_client import gemini_client

MODERATION_SYSTEM_INSTRUCTION = (
    "You are a strict live sports chat moderator. "
    "Evaluate the message for hate speech, slurs, harassment, threats of violence, "
    "severe abusive language, or harmful explicit content. "
    "Normal cricket banter and cheering (e.g. 'What a shot!', 'Bowled him!') MUST be approved. "
    "Respond ONLY with JSON: {\"allowed\": true|false, \"reason\": \"short reason\"}."
)

# Deterministic fallback blocklist patterns (whole words / phrases)
_BLOCK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(kill\s+you|i\s+will\s+kill|die\s+you|death\s+threat|bomb\s+the|shoot\s+you)\b", re.I), "threat"),
    (re.compile(r"\b(fuck(?:ing|er|ed|s)?|motherfucker|shit(?:ty|head)?|bitch(?:es)?|bastard|asshole|dickhead|cunt|slut|whore)\b", re.I), "abusive_language"),
    (re.compile(r"\b(idiot|stupid\s+loser|go\s+die|kill\s+yourself|kys)\b", re.I), "harassment"),
    (re.compile(r"\b(nigger|faggot|retard(?:ed)?|chink|kike|spic)\b", re.I), "hate_speech"),
    (re.compile(r"\b(porn|xxx|nude\s+pics|sex\s+video|rape)\b", re.I), "explicit_content"),
]


def deterministic_moderate(text: str) -> Tuple[bool, str]:
    """Fast local rule-based moderation check used both pre-flight and as fallback."""
    cleaned = text.strip()
    if not cleaned:
        return False, "empty_message"

    # Reject extreme repeated spam characters or obfuscation bypass checks
    normalized = re.sub(r"[*_\-.]+", "", cleaned)
    for pattern, reason in _BLOCK_PATTERNS:
        if pattern.search(cleaned) or pattern.search(normalized):
            return False, reason

    return True, "approved"


async def moderate_chat_message(text: str) -> Tuple[bool, str, str]:
    """
    Moderate a chat message using deterministic rules + Gemini (when configured).

    Returns (allowed, reason, source) where source is 'rule', 'ai', or 'fallback'.
    Fails safely: if Gemini errors or returns malformed JSON, deterministic check decides.
    """
    allowed, reason = deterministic_moderate(text)
    if not allowed:
        return False, reason, "rule"

    if not gemini_client.is_configured:
        return True, "approved", "fallback"

    prompt = f"User chat message to moderate:\n\"\"\"{text}\"\"\""
    raw = await gemini_client.generate_text(
        prompt=prompt,
        system_instruction=MODERATION_SYSTEM_INSTRUCTION,
        temperature=0.0,
        timeout=5.0,
        max_retries=1,
    )
    if not raw:
        # Gemini unavailable — deterministic rule check already passed
        return True, "approved", "fallback"

    try:
        cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(cleaned)
        ai_allowed = bool(data.get("allowed", False))
        ai_reason = str(data.get("reason", "policy_violation" if not ai_allowed else "approved"))[:200]
        return ai_allowed, ai_reason, "ai"
    except Exception:
        # Fail-safe fallback to deterministic pass already verified above
        return True, "approved", "fallback"
