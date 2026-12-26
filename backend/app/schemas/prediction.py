from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

PredictionBucket = Literal["0-5", "6-10", "11+"]


class PredictionCreateRequest(BaseModel):
    innings: int = Field(..., ge=1, le=2)
    over: int = Field(..., ge=0, le=50)
    bucket: PredictionBucket


class PredictionOut(BaseModel):
    id: str
    user_id: str
    match_id: str
    innings: int
    over: int
    bucket: PredictionBucket
    actual_runs: Optional[int] = None
    points: int
    status: str
    created_at: datetime
    scored_at: Optional[datetime] = None


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: str
    name: str
    avatar: Optional[str] = None
    total_points: int
    correct_predictions: int
    total_predictions: int


class LeaderboardResponse(BaseModel):
    match_id: str
    leaderboard: List[LeaderboardEntry]
    user_rank: Optional[LeaderboardEntry] = None
