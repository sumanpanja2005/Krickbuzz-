from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import case, desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ConflictError
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import LeaderboardEntry, LeaderboardResponse, PredictionOut

BUCKET_ORDER = ["0-5", "6-10", "11+"]


def runs_to_bucket(runs: int) -> str:
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def calculate_prediction_points(predicted_bucket: str, actual_runs: int) -> int:
    """
    Prediction scoring:
    - Exact bucket match: 10 points
    - Adjacent bucket (0-5 <-> 6-10 <-> 11+): 3 points
    - Otherwise: 0 points
    """
    actual_bucket = runs_to_bucket(actual_runs)
    p_idx = BUCKET_ORDER.index(predicted_bucket)
    a_idx = BUCKET_ORDER.index(actual_bucket)
    diff = abs(p_idx - a_idx)
    if diff == 0:
        return 10
    if diff == 1:
        return 3
    return 0


def serialize_prediction(pred: Prediction, match_identifier: str) -> PredictionOut:
    return PredictionOut(
        id=pred.id,
        user_id=pred.user_id,
        match_id=match_identifier,
        innings=pred.innings,
        over=pred.over_number,
        bucket=pred.bucket,  # type: ignore[arg-type]
        actual_runs=pred.actual_runs,
        points=pred.points,
        status=pred.status,
        created_at=pred.created_at,
        scored_at=pred.scored_at,
    )


async def create_prediction(
    session: AsyncSession,
    match: Match,
    user: User,
    innings: int,
    over_number: int,
    bucket: str,
) -> PredictionOut:
    if bucket not in BUCKET_ORDER:
        raise AppException("Invalid prediction bucket. Choose '0-5', '6-10', or '11+'.", 422, "invalid_bucket")

    if over_number >= match.total_overs:
        raise AppException(
            f"Over {over_number} exceeds match total overs ({match.total_overs}).",
            400,
            "invalid_over",
        )

    # Lock check: reject past innings
    if innings < match.current_innings:
        raise AppException("Predictions are locked for completed innings.", 400, "prediction_locked")

    # Lock check: reject over that has already started or finished
    if innings == match.current_innings:
        inn_res = await session.execute(
            select(Innings).where(
                Innings.match_id == match.id,
                Innings.innings_number == innings,
            )
        )
        curr_inn = inn_res.scalar_one_or_none()
        if curr_inn is not None:
            current_over = curr_inn.legal_balls // 6
            if over_number < current_over:
                raise AppException(
                    f"Over {over_number} is already completed. Predictions are locked.",
                    400,
                    "prediction_locked",
                )
            # Check if ANY ball (legal or illegal like a wide) has already been bowled in target over
            ball_exists_res = await session.execute(
                select(func.count(Ball.id)).where(
                    Ball.match_id == match.id,
                    Ball.innings_number == innings,
                    Ball.over_number == over_number,
                )
            )
            if int(ball_exists_res.scalar() or 0) > 0:
                raise AppException(
                    f"Over {over_number} has already started. Predictions are locked.",
                    400,
                    "prediction_locked",
                )

    # Check duplicate explicitly for a clean 409 response
    dup_res = await session.execute(
        select(Prediction).where(
            Prediction.user_id == user.id,
            Prediction.match_id == match.id,
            Prediction.innings == innings,
            Prediction.over_number == over_number,
        )
    )
    if dup_res.scalar_one_or_none() is not None:
        raise ConflictError(
            f"You have already submitted a prediction for innings {innings}, over {over_number}."
        )

    pred = Prediction(
        user_id=user.id,
        match_id=match.id,
        innings=innings,
        over_number=over_number,
        bucket=bucket,
        points=0,
        status="pending",
    )
    session.add(pred)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError(
            f"You have already submitted a prediction for innings {innings}, over {over_number}."
        )
    await session.refresh(pred)
    return serialize_prediction(pred, match.match_identifier)


async def score_predictions_for_over(
    session: AsyncSession,
    match_id: str,
    innings_number: int,
    over_number: int,
) -> Dict[str, Any]:
    """
    Calculate actual runs scored in (match_id, innings_number, over_number) from persisted
    Ball rows and score all pending predictions for that over atomically.
    """
    runs_res = await session.execute(
        select(func.coalesce(func.sum(Ball.total_runs), 0)).where(
            Ball.match_id == match_id,
            Ball.innings_number == innings_number,
            Ball.over_number == over_number,
        )
    )
    actual_runs = int(runs_res.scalar() or 0)

    preds_res = await session.execute(
        select(Prediction).where(
            Prediction.match_id == match_id,
            Prediction.innings == innings_number,
            Prediction.over_number == over_number,
            Prediction.status == "pending",
        )
    )
    preds = list(preds_res.scalars().all())
    now = datetime.now(timezone.utc)
    for pred in preds:
        pred.actual_runs = actual_runs
        pred.points = calculate_prediction_points(pred.bucket, actual_runs)
        pred.status = "scored"
        pred.scored_at = now

    if preds:
        await session.flush()

    return {
        "actual_runs": actual_runs,
        "actual_bucket": runs_to_bucket(actual_runs),
        "scored_count": len(preds),
    }


async def get_user_predictions(
    session: AsyncSession,
    match: Match,
    user: User,
) -> List[PredictionOut]:
    res = await session.execute(
        select(Prediction)
        .where(Prediction.match_id == match.id, Prediction.user_id == user.id)
        .order_by(Prediction.created_at.desc())
    )
    return [serialize_prediction(p, match.match_identifier) for p in res.scalars().all()]


async def get_leaderboard(
    session: AsyncSession,
    match: Match,
    current_user_id: Optional[str] = None,
) -> LeaderboardResponse:
    """Efficient SQL aggregation for the match prediction leaderboard."""
    stmt = (
        select(
            User.id,
            User.name,
            User.avatar,
            func.coalesce(func.sum(Prediction.points), 0).label("total_points"),
            func.sum(case((Prediction.points == 10, 1), else_=0)).label("correct_predictions"),
            func.count(Prediction.id).label("total_predictions"),
        )
        .join(Prediction, Prediction.user_id == User.id)
        .where(Prediction.match_id == match.id)
        .group_by(User.id, User.name, User.avatar)
        .order_by(desc("total_points"), desc("correct_predictions"), User.name.asc())
    )
    rows = (await session.execute(stmt)).all()

    entries: List[LeaderboardEntry] = []
    user_entry: Optional[LeaderboardEntry] = None
    for idx, row in enumerate(rows, start=1):
        entry = LeaderboardEntry(
            rank=idx,
            user_id=row[0],
            name=row[1],
            avatar=row[2],
            total_points=int(row[3] or 0),
            correct_predictions=int(row[4] or 0),
            total_predictions=int(row[5] or 0),
        )
        entries.append(entry)
        if current_user_id and entry.user_id == current_user_id:
            user_entry = entry

    return LeaderboardResponse(
        match_id=match.match_identifier,
        leaderboard=entries,
        user_rank=user_entry,
    )
