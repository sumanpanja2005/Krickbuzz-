from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ChatCreateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)


class ChatMessageOut(BaseModel):
    id: str
    user_id: str
    user_name: str
    user_avatar: Optional[str] = None
    match_id: str
    text: str
    moderation_status: str
    timestamp: datetime


class ChatListResponse(BaseModel):
    messages: List[ChatMessageOut]


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=400)


class AskResponse(BaseModel):
    answer: str
    grounded: bool = True
    source: Optional[str] = None
