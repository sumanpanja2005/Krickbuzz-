import html
from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.moderation import moderate_chat_message
from app.core.config import settings
from app.core.exceptions import ModerationRejectedError, RateLimitError
from app.middleware.rate_limit import SlidingWindowRateLimiter
from app.models.chat_message import ChatMessage
from app.models.match import Match
from app.models.user import User
from app.schemas.chat import ChatMessageOut
from app.websocket.events import build_chat_event
from app.websocket.manager import ws_manager

chat_rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.CHAT_RATE_LIMIT_MAX_MESSAGES,
    window_seconds=settings.CHAT_RATE_LIMIT_WINDOW_SECONDS,
)


async def post_chat_message(
    session: AsyncSession,
    match: Match,
    user: User,
    raw_text: str,
) -> ChatMessageOut:
    # 1. Rate limiting: max 5 messages per 10 seconds per user
    rate_key = f"chat:{match.match_identifier}:{user.id}"
    allowed, retry_after = await chat_rate_limiter.check(rate_key)
    if not allowed:
        raise RateLimitError(
            f"Rate limit exceeded: max {settings.CHAT_RATE_LIMIT_MAX_MESSAGES} messages "
            f"per {settings.CHAT_RATE_LIMIT_WINDOW_SECONDS} seconds.",
            retry_after=retry_after,
        )

    # 2. Sanitize whitespace / control characters (keep text human-readable; escape on render or safe text)
    cleaned_text = " ".join(raw_text.strip().split())
    if not cleaned_text:
        raise ModerationRejectedError("Message cannot be empty.", reason="empty_message")

    # 3. AI + deterministic moderation (HTTP 422 on rejection)
    mod_allowed, mod_reason, _source = await moderate_chat_message(cleaned_text)
    if not mod_allowed:
        raise ModerationRejectedError(
            f"Message blocked by chat moderation ({mod_reason}).",
            reason=mod_reason,
        )

    # 4. Persist accepted message
    safe_text = html.unescape(cleaned_text)
    msg = ChatMessage(
        user_id=user.id,
        match_id=match.id,
        text=safe_text,
        moderation_status="approved",
        moderation_reason=None,
    )
    session.add(msg)
    await session.commit()
    await session.refresh(msg)

    # 5. Broadcast in real time via WebSocket (+ Redis Pub/Sub)
    event = build_chat_event(msg, user, match.match_identifier)
    await ws_manager.broadcast(match.match_identifier, event)

    return ChatMessageOut(
        id=msg.id,
        user_id=user.id,
        user_name=user.name,
        user_avatar=user.avatar,
        match_id=match.match_identifier,
        text=msg.text,
        moderation_status=msg.moderation_status,
        timestamp=msg.timestamp,
    )


async def list_chat_messages(
    session: AsyncSession,
    match: Match,
    limit: int = 100,
) -> List[ChatMessageOut]:
    stmt = (
        select(ChatMessage, User)
        .join(User, ChatMessage.user_id == User.id)
        .where(
            ChatMessage.match_id == match.id,
            ChatMessage.moderation_status == "approved",
        )
        .order_by(ChatMessage.timestamp.desc())
        .limit(limit)
    )
    rows = list((await session.execute(stmt)).all())
    rows.reverse()  # Chronological order oldest -> newest
    return [
        ChatMessageOut(
            id=msg.id,
            user_id=user.id,
            user_name=user.name,
            user_avatar=user.avatar,
            match_id=match.match_identifier,
            text=msg.text,
            moderation_status=msg.moderation_status,
            timestamp=msg.timestamp,
        )
        for msg, user in rows
    ]
