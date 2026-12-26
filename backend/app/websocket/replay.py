from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ball import Ball
from app.websocket.events import build_ball_event


async def fetch_missed_balls(
    session: AsyncSession,
    match_db_id: str,
    match_identifier: str,
    since_seq: int,
    limit: int = 1000,
) -> List[Dict[str, Any]]:
    """Fetch persisted ball events strictly after since_seq in ascending seq order."""
    stmt = (
        select(Ball)
        .where(Ball.match_id == match_db_id, Ball.seq > since_seq)
        .order_by(Ball.seq.asc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    balls = result.scalars().all()
    return [build_ball_event(b, match_identifier) for b in balls]


def merge_replay_and_buffer(
    highest_sent_seq: int,
    buffered_events: List[Dict[str, Any]],
) -> tuple[List[Dict[str, Any]], int]:
    """
    Deduplicate and order buffered events arriving during replay.

    Ball events with seq <= highest_sent_seq are discarded.
    Remaining ball events are emitted strictly ascending by seq.
    Non-ball events keep their arrival order after/between balls.
    """
    ball_events: Dict[int, Dict[str, Any]] = {}
    other_events: List[Dict[str, Any]] = []

    for event in buffered_events:
        if event.get("type") == "ball" and isinstance(event.get("seq"), int):
            seq = event["seq"]
            if seq > highest_sent_seq:
                ball_events[seq] = event
        else:
            other_events.append(event)

    ordered: List[Dict[str, Any]] = []
    for seq in sorted(ball_events.keys()):
        ordered.append(ball_events[seq])
        if seq > highest_sent_seq:
            highest_sent_seq = seq

    ordered.extend(other_events)
    return ordered, highest_sent_seq
