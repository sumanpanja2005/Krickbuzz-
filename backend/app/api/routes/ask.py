from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.ask_match import answer_match_question
from app.database.connection import get_db
from app.schemas.chat import AskRequest, AskResponse
from app.services.match_service import get_match_by_id_or_identifier

router = APIRouter(prefix="/api/matches", tags=["Ask the Match"])


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_the_match(
    match_id: str,
    payload: AskRequest,
    db: AsyncSession = Depends(get_db),
):
    match = await get_match_by_id_or_identifier(db, match_id)
    answer, grounded, source = await answer_match_question(
        session=db,
        match=match,
        question=payload.question,
    )
    return AskResponse(answer=answer, grounded=grounded, source=source)
