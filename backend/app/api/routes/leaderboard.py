from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_optional_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.prediction import LeaderboardResponse
from app.services.match_service import get_match_by_id_or_identifier
from app.services.prediction_service import get_leaderboard

router = APIRouter(prefix="/api/matches", tags=["Leaderboard"])


@router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
async def match_leaderboard(
    match_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    match = await get_match_by_id_or_identifier(db, match_id)
    return await get_leaderboard(
        session=db,
        match=match,
        current_user_id=user.id if user else None,
    )
