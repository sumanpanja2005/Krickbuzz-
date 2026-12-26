import asyncio
import json
import logging
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.commentary import deterministic_commentary, generate_ai_commentary
from app.ai.innings_summary import generate_innings_summary
from app.core.config import settings
from app.database.connection import AsyncSessionLocal
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.simulator.scoring import (
    DeliveryOutcome,
    apply_delivery_to_state,
    format_overs,
    generate_delivery_outcome,
    initial_sim_state,
)
from app.websocket.events import (
    build_ball_event,
    build_commentary_update_event,
    build_leaderboard_update_event,
    build_match_state_event,
)
from app.websocket.manager import ws_manager

logger = logging.getLogger("krikbuzz.simulator")

# Per-match asyncio lock ensures atomic sequence allocation within a single process (critical for SQLite)
_match_locks: Dict[str, asyncio.Lock] = {}


def _get_match_lock(match_identifier: str) -> asyncio.Lock:
    if match_identifier not in _match_locks:
        _match_locks[match_identifier] = asyncio.Lock()
    return _match_locks[match_identifier]


async def ensure_demo_match(session: AsyncSession) -> Match:
    """Ensure the always-live `demo` match exists in PostgreSQL/SQLite."""
    demo_id = settings.DEMO_MATCH_ID
    result = await session.execute(
        select(Match).where(Match.match_identifier == demo_id)
    )
    match = result.scalar_one_or_none()
    if match is not None:
        return match

    team_a = "Mumbai Strikers"
    team_b = "Bengaluru Challengers"
    state = initial_sim_state(team_a, team_b, cycle=1)

    match = Match(
        match_identifier=demo_id,
        title="Krikbuzz Live Demo T20",
        team_a=team_a,
        team_b=team_b,
        status="live",
        current_innings=1,
        total_overs=20,
        last_seq=0,
        venue="Wankhede Virtual Arena, Mumbai",
        sim_state_json=json.dumps(state),
    )
    session.add(match)
    await session.flush()

    innings_1 = Innings(
        match_id=match.id,
        innings_number=1,
        batting_team=team_a,
        bowling_team=team_b,
        status="live",
    )
    session.add(innings_1)
    await session.commit()
    await session.refresh(match)
    logger.info("Initialized always-live demo match (id=%s, identifier=%s)", match.id, match.match_identifier)
    return match


async def _schedule_ai_commentary_update(
    ball_id: str,
    match_identifier: str,
    seq: int,
    ball_payload: Dict[str, Any],
) -> None:
    """
    Asynchronously upgrade fallback commentary with Gemini commentary after the
    live ball event has already been persisted and broadcast.
    Never blocks live score delivery.
    """
    if not settings.has_gemini:
        return
    try:
        text, status = await generate_ai_commentary(ball_payload)
        if status != "ai" or not text:
            return
        async with AsyncSessionLocal() as session:
            ball = await session.get(Ball, ball_id)
            if ball is None:
                return
            ball.commentary = text
            ball.ai_commentary_status = "ai"
            await session.commit()
        update_evt = build_commentary_update_event(
            match_identifier=match_identifier,
            seq=seq,
            commentary=text,
            status="ai",
        )
        await ws_manager.broadcast(match_identifier, update_evt)
    except Exception as exc:
        logger.debug("Async AI commentary update skipped for seq=%d: %s", seq, exc)


async def _compute_innings_top_performers(session: AsyncSession, innings_id: str):
    from sqlalchemy import case, desc, func

    bat_stmt = (
        select(
            Ball.batter,
            func.sum(Ball.batter_runs).label("runs"),
            func.sum(case((Ball.is_legal.is_(True), 1), else_=0)).label("balls"),
        )
        .where(Ball.innings_id == innings_id)
        .group_by(Ball.batter)
        .order_by(desc("runs"))
        .limit(1)
    )
    bat_row = (await session.execute(bat_stmt)).first()
    top_scorer = (
        {"name": bat_row[0], "runs": int(bat_row[1] or 0), "balls": int(bat_row[2] or 0)}
        if bat_row
        else None
    )

    bowl_stmt = (
        select(
            Ball.bowler,
            func.sum(case((Ball.wicket.is_(True), 1), else_=0)).label("wkts"),
            func.sum(case((Ball.extra_type.in_(("bye", "legbye")), 0), else_=Ball.total_runs)).label("runs"),
        )
        .where(Ball.innings_id == innings_id)
        .group_by(Ball.bowler)
        .order_by(desc("wkts"), "runs")
        .limit(1)
    )
    bowl_row = (await session.execute(bowl_stmt)).first()
    best_bowler = (
        {"name": bowl_row[0], "wickets": int(bowl_row[1] or 0), "runs": int(bowl_row[2] or 0)}
        if bowl_row
        else None
    )
    return top_scorer, best_bowler


async def simulate_one_ball(
    session: AsyncSession,
    match_identifier: str,
    forced_outcome: Optional[DeliveryOutcome] = None,
    broadcast: bool = True,
    loop_on_complete: bool = True,
) -> Dict[str, Any]:
    """
    Atomically simulate, persist, and broadcast exactly one delivery.

    Guarantees:
    - Strictly increasing per-match sequence number (`match.last_seq`).
    - Exact cricket scoring rules (legal balls, extras, strike rotation, overs, wickets).
    - Automatic prediction scoring when an over completes.
    - Non-blocking AI commentary triggered only AFTER DB commit & WS broadcast.
    """
    from app.services.prediction_service import score_predictions_for_over

    lock = _get_match_lock(match_identifier)
    async with lock:
        stmt = select(Match).where(Match.match_identifier == match_identifier)
        if not settings.is_sqlite:
            stmt = stmt.with_for_update()
        result = await session.execute(stmt)
        match = result.scalar_one_or_none()
        if match is None:
            raise ValueError(f"Match '{match_identifier}' not found")

        # Handle restarting demo match cleanly if previously completed
        if match.status == "completed":
            if not loop_on_complete:
                return {"status": "completed", "match_id": match.match_identifier}
            await _reset_match_for_new_cycle(session, match)

        # Load current innings
        inn_res = await session.execute(
            select(Innings).where(
                Innings.match_id == match.id,
                Innings.innings_number == match.current_innings,
            )
        )
        innings = inn_res.scalar_one_or_none()
        if innings is None:
            batting_team = match.team_a if match.current_innings == 1 else match.team_b
            bowling_team = match.team_b if match.current_innings == 1 else match.team_a
            innings = Innings(
                match_id=match.id,
                innings_number=match.current_innings,
                batting_team=batting_team,
                bowling_team=bowling_team,
                status="live",
            )
            session.add(innings)
            await session.flush()

        # Load persisted simulator state
        if match.sim_state_json:
            try:
                state = json.loads(match.sim_state_json)
            except json.JSONDecodeError:
                state = initial_sim_state(innings.batting_team, innings.bowling_team)
        else:
            state = initial_sim_state(innings.batting_team, innings.bowling_team)

        # Generate delivery
        outcome = forced_outcome or generate_delivery_outcome()

        legal_before = innings.legal_balls
        over_number = legal_before // 6
        ball_number = (legal_before % 6) + 1

        legal_after = legal_before + (1 if outcome.is_legal else 0)
        wickets_after = innings.wickets + (1 if outcome.wicket else 0)
        total_runs_after = innings.total_runs + outcome.total_runs

        state, batter, bowler, dismissed_batter = apply_delivery_to_state(
            state=state,
            outcome=outcome,
            legal_balls_after=legal_after,
            wickets_after=wickets_after,
        )

        # Atomic sequence increment
        next_seq = match.last_seq + 1
        match.last_seq = next_seq
        match.status = "live"

        # Update innings aggregates
        innings.total_runs = total_runs_after
        innings.wickets = wickets_after
        innings.legal_balls = legal_after
        innings.extras_total += outcome.extras
        if outcome.extra_type == "wide":
            innings.wides += outcome.extras
        elif outcome.extra_type == "noball":
            innings.no_balls += outcome.extras
        elif outcome.extra_type == "bye":
            innings.byes += outcome.extras
        elif outcome.extra_type == "legbye":
            innings.leg_byes += outcome.extras
        if outcome.batter_runs == 4:
            innings.fours += 1
        elif outcome.batter_runs == 6:
            innings.sixes += 1

        ball_data_for_commentary = {
            "over_number": over_number,
            "ball_number": ball_number,
            "batter": batter,
            "bowler": bowler,
            "batter_runs": outcome.batter_runs,
            "extras": outcome.extras,
            "total_runs": outcome.total_runs,
            "extra_type": outcome.extra_type,
            "is_legal": outcome.is_legal,
            "wicket": outcome.wicket,
            "dismissal_type": outcome.dismissal_type,
        }
        fallback_comm = deterministic_commentary(ball_data_for_commentary)

        ball = Ball(
            match_id=match.id,
            innings_id=innings.id,
            innings_number=innings.innings_number,
            seq=next_seq,
            over_number=over_number,
            ball_number=ball_number,
            batter=batter,
            bowler=bowler,
            batter_runs=outcome.batter_runs,
            extras=outcome.extras,
            total_runs=outcome.total_runs,
            innings_total_runs=total_runs_after,
            innings_wickets=wickets_after,
            extra_type=outcome.extra_type,
            is_legal=outcome.is_legal,
            wicket=outcome.wicket,
            dismissal_type=outcome.dismissal_type,
            dismissed_batter=dismissed_batter,
            commentary=fallback_comm,
            ai_commentary_status="fallback",
        )
        session.add(ball)
        match.sim_state_json = json.dumps(state)
        await session.flush()

        # Check over completion -> automatically score predictions
        over_completed = outcome.is_legal and legal_after > 0 and legal_after % 6 == 0
        scoring_result: Optional[Dict[str, Any]] = None
        if over_completed:
            scoring_result = await score_predictions_for_over(
                session=session,
                match_id=match.id,
                innings_number=innings.innings_number,
                over_number=over_number,
            )

        # Check innings completion
        max_legal_balls = match.total_overs * 6
        target_chased = (
            innings.innings_number == 2
            and innings.target is not None
            and innings.total_runs >= innings.target
        )
        innings_ended = (
            innings.wickets >= 10
            or innings.legal_balls >= max_legal_balls
            or target_chased
        )

        state_event: Optional[Dict[str, Any]] = None
        if innings_ended:
            # Score the partial final over if all-out or chased mid-over
            if not over_completed:
                scoring_result = await score_predictions_for_over(
                    session=session,
                    match_id=match.id,
                    innings_number=innings.innings_number,
                    over_number=over_number,
                )
            innings.status = "completed"
            top_scorer, best_bowler = await _compute_innings_top_performers(session, innings.id)
            summary = await generate_innings_summary(
                batting_team=innings.batting_team,
                bowling_team=innings.bowling_team,
                total_runs=innings.total_runs,
                wickets=innings.wickets,
                overs=format_overs(innings.legal_balls),
                top_scorer=top_scorer,
                best_bowler=best_bowler,
                fours=innings.fours,
                sixes=innings.sixes,
            )
            innings.summary_json = json.dumps(summary)

            if innings.innings_number == 1:
                target = innings.total_runs + 1
                match.current_innings = 2
                match.status = "live"
                next_state = initial_sim_state(
                    match.team_b,
                    match.team_a,
                    cycle=int(state.get("cycle", 1)),
                )
                match.sim_state_json = json.dumps(next_state)
                inn2_res = await session.execute(
                    select(Innings).where(
                        Innings.match_id == match.id,
                        Innings.innings_number == 2,
                    )
                )
                inn2 = inn2_res.scalar_one_or_none()
                if inn2 is None:
                    inn2 = Innings(
                        match_id=match.id,
                        innings_number=2,
                        batting_team=match.team_b,
                        bowling_team=match.team_a,
                        target=target,
                        status="live",
                    )
                    session.add(inn2)
                else:
                    inn2.batting_team = match.team_b
                    inn2.bowling_team = match.team_a
                    inn2.total_runs = 0
                    inn2.wickets = 0
                    inn2.legal_balls = 0
                    inn2.extras_total = 0
                    inn2.wides = 0
                    inn2.no_balls = 0
                    inn2.byes = 0
                    inn2.leg_byes = 0
                    inn2.fours = 0
                    inn2.sixes = 0
                    inn2.target = target
                    inn2.status = "live"
                    inn2.summary_json = None
                state_event = build_match_state_event(
                    match_identifier=match.match_identifier,
                    status="live",
                    current_innings=2,
                    last_seq=match.last_seq,
                    result_text=f"{match.team_b} need {target} runs to win.",
                    summary=summary,
                )
            else:
                target = innings.target or 0
                if innings.total_runs >= target:
                    wkts_left = max(0, 10 - innings.wickets)
                    result_text = f"{match.team_b} won by {wkts_left} wicket(s)!"
                elif innings.total_runs == target - 1:
                    result_text = "Match tied!"
                else:
                    runs_margin = (target - 1) - innings.total_runs
                    result_text = f"{match.team_a} won by {runs_margin} run(s)!"
                match.status = "completed"
                match.result_text = result_text
                state_event = build_match_state_event(
                    match_identifier=match.match_identifier,
                    status="completed",
                    current_innings=2,
                    last_seq=match.last_seq,
                    result_text=result_text,
                    summary=summary,
                )

        # Build canonical WS event BEFORE commit returns
        ball_event = build_ball_event(ball, match.match_identifier, legal_balls=legal_after)
        ball_id = ball.id
        match_ident = match.match_identifier
        await session.commit()

        # Broadcast live event immediately (sub-second target!)
        if broadcast:
            await ws_manager.broadcast(match_ident, ball_event)

            if scoring_result and scoring_result.get("scored_count", 0) > 0:
                lb_evt = build_leaderboard_update_event(
                    match_identifier=match_ident,
                    innings=innings.innings_number,
                    over_number=over_number,
                    actual_runs=scoring_result["actual_runs"],
                    scored_count=scoring_result["scored_count"],
                )
                await ws_manager.broadcast(match_ident, lb_evt)

            if state_event:
                await ws_manager.broadcast(match_ident, state_event)

            # Fire-and-forget async AI commentary update (never blocks delivery!)
            if settings.has_gemini:
                asyncio.create_task(
                    _schedule_ai_commentary_update(
                        ball_id=ball_id,
                        match_identifier=match_ident,
                        seq=next_seq,
                        ball_payload=ball_data_for_commentary,
                    )
                )

        return ball_event


async def _reset_match_for_new_cycle(session: AsyncSession, match: Match) -> None:
    """
    Restart the demo match into a fresh T20 innings while preserving strictly
    increasing `match.last_seq` for continuous WebSocket replay reliability.
    """
    prev_state = {}
    if match.sim_state_json:
        try:
            prev_state = json.loads(match.sim_state_json)
        except Exception:
            prev_state = {}
    next_cycle = int(prev_state.get("cycle", 1)) + 1

    # Remove previous cycle innings aggregates? No — reset innings 1 and remove innings 2
    # Wait: Balls reference innings_id with ON DELETE CASCADE, so to keep ball replay intact
    # we keep innings 1 and reset its counters for the new live cycle, while keeping match.last_seq.
    inn_res = await session.execute(
        select(Innings).where(Innings.match_id == match.id)
    )
    existing = {i.innings_number: i for i in inn_res.scalars().all()}
    inn1 = existing.get(1)
    if inn1 is None:
        inn1 = Innings(
            match_id=match.id,
            innings_number=1,
            batting_team=match.team_a,
            bowling_team=match.team_b,
            status="live",
        )
        session.add(inn1)
    else:
        inn1.total_runs = 0
        inn1.wickets = 0
        inn1.legal_balls = 0
        inn1.extras_total = 0
        inn1.wides = 0
        inn1.no_balls = 0
        inn1.byes = 0
        inn1.leg_byes = 0
        inn1.fours = 0
        inn1.sixes = 0
        inn1.target = None
        inn1.status = "live"
        inn1.summary_json = None

    inn2 = existing.get(2)
    if inn2 is not None:
        inn2.total_runs = 0
        inn2.wickets = 0
        inn2.legal_balls = 0
        inn2.extras_total = 0
        inn2.wides = 0
        inn2.no_balls = 0
        inn2.byes = 0
        inn2.leg_byes = 0
        inn2.fours = 0
        inn2.sixes = 0
        inn2.target = None
        inn2.status = "upcoming"
        inn2.summary_json = None

    match.current_innings = 1
    match.status = "live"
    match.result_text = f"Live Match Cycle #{next_cycle} underway!"
    match.sim_state_json = json.dumps(initial_sim_state(match.team_a, match.team_b, cycle=next_cycle))
    await session.flush()
    logger.info("Demo match '%s' rolled into fresh cycle #%d (last_seq=%d)", match.match_identifier, next_cycle, match.last_seq)
