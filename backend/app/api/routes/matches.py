from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.schemas.match import BallsResponse, MatchDetailOut, MatchListResponse
from app.services.match_service import (
    get_balls_since,
    get_match_detail,
    list_matches_summary,
)

router = APIRouter(prefix="/api/matches", tags=["Matches"])


@router.get("", response_model=MatchListResponse)
async def list_matches(db: AsyncSession = Depends(get_db)):
    matches = await list_matches_summary(db)
    return MatchListResponse(matches=matches)


@router.get("/{match_id}", response_model=MatchDetailOut)
async def get_match(match_id: str, db: AsyncSession = Depends(get_db)):
    return await get_match_detail(db, match_id)


@router.get("/{match_id}/balls", response_model=BallsResponse)
async def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=1000, ge=1, le=5000),
    db: AsyncSession = Depends(get_db),
):
    balls = await get_balls_since(db, match_id, since=since, limit=limit)
    return BallsResponse(balls=balls)
