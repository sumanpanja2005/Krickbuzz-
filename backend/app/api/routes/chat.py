from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.chat import ChatCreateRequest, ChatListResponse, ChatMessageOut
from app.services.chat_service import list_chat_messages, post_chat_message
from app.services.match_service import get_match_by_id_or_identifier

router = APIRouter(prefix="/api/matches", tags=["Fan Chat"])


@router.get("/{match_id}/chat", response_model=ChatListResponse)
async def get_chat_history(
    match_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    match = await get_match_by_id_or_identifier(db, match_id)
    messages = await list_chat_messages(db, match, limit=limit)
    return ChatListResponse(messages=messages)


@router.post(
    "/{match_id}/chat",
    response_model=ChatMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def send_chat_message(
    match_id: str,
    payload: ChatCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    match = await get_match_by_id_or_identifier(db, match_id)
    return await post_chat_message(
        session=db,
        match=match,
        user=user,
        raw_text=payload.text,
    )
