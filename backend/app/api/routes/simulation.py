from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_admin
from app.database.connection import get_db
from app.models.user import User
from app.services.match_service import get_match_by_id_or_identifier
from app.simulator.engine import simulate_one_ball

router = APIRouter(prefix="/api/matches", tags=["Simulation"])


@router.post("/{match_id}/simulate")
async def trigger_simulation_ball(
    match_id: str,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin-only endpoint to manually advance the match by one simulated delivery."""
    match = await get_match_by_id_or_identifier(db, match_id)
    event = await simulate_one_ball(
        session=db,
        match_identifier=match.match_identifier,
        broadcast=True,
        loop_on_complete=True,
    )
    return {"status": "simulated", "triggered_by": admin_user.email, "event": event}
