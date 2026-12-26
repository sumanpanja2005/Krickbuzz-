from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class BallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    match_id: str
    innings_id: str
    innings: int
    seq: int
    over: int
    ball: int
    batter: str
    bowler: str
    batter_runs: int
    extras: int
    runs: int
    totalRuns: int
    wickets: int
    extra_type: Optional[str] = None
    isLegal: bool
    wicket: bool
    dismissal_type: Optional[str] = None
    dismissed_batter: Optional[str] = None
    commentary: str
    ai_commentary_status: str
    timestamp: datetime


class BallsResponse(BaseModel):
    balls: List[BallOut]


class BatterStat(BaseModel):
    name: str
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: float
    is_striker: bool = False
    is_on_crease: bool = False
    is_out: bool = False
    dismissal: Optional[str] = None


class BowlerStat(BaseModel):
    name: str
    overs: str
    legal_balls: int
    runs: int
    wickets: int
    economy: float
    is_current: bool = False


class InningsDetail(BaseModel):
    id: str
    innings_number: int
    batting_team: str
    bowling_team: str
    total_runs: int
    wickets: int
    legal_balls: int
    overs: str
    run_rate: float
    required_run_rate: Optional[float] = None
    target: Optional[int] = None
    extras_total: int
    wides: int
    no_balls: int
    byes: int
    leg_byes: int
    fours: int
    sixes: int
    status: str
    summary: Optional[Dict[str, Any]] = None


class MatchSummaryOut(BaseModel):
    id: str
    match_identifier: str
    title: Optional[str] = None
    team_a: str
    team_b: str
    status: str
    current_innings: int
    total_overs: int
    last_seq: int
    venue: Optional[str] = None
    result_text: Optional[str] = None
    innings: List[InningsDetail] = []
    created_at: datetime
    updated_at: datetime


class MatchDetailOut(MatchSummaryOut):
    batting_scorecard: List[BatterStat] = []
    bowling_scorecard: List[BowlerStat] = []
    current_partnership: Dict[str, Any] = {}
    recent_overs: List[Dict[str, Any]] = []
    recent_balls: List[BallOut] = []
    current_over_number: int = 0
    current_striker: Optional[str] = None
    current_non_striker: Optional[str] = None
    current_bowler: Optional[str] = None


class MatchListResponse(BaseModel):
    matches: List[MatchSummaryOut]
