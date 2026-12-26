from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.user import User
from app.schemas.prediction import PredictionCreateRequest, PredictionOut
from app.services.match_service import get_match_by_id_or_identifier
from app.services.prediction_service import create_prediction, get_user_predictions

router = APIRouter(prefix="/api/matches", tags=["Predictions"])


@router.post(
    "/{match_id}/predictions",
    response_model=PredictionOut,
    status_code=status.HTTP_201_CREATED,
)
async def submit_prediction(
    match_id: str,
    payload: PredictionCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    match = await get_match_by_id_or_identifier(db, match_id)
    return await create_prediction(
        session=db,
        match=match,
        user=user,
        innings=payload.innings,
        over_number=payload.over,
        bucket=payload.bucket,
    )


@router.get("/{match_id}/predictions/me", response_model=List[PredictionOut])
async def my_predictions(
    match_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    match = await get_match_by_id_or_identifier(db, match_id)
    return await get_user_predictions(session=db, match=match, user=user)
