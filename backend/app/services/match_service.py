import json
from collections import defaultdict
from typing import Any, Dict, List, Optional

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match
from app.schemas.match import (
    BallOut,
    BatterStat,
    BowlerStat,
    InningsDetail,
    MatchDetailOut,
    MatchSummaryOut,
)
from app.simulator.scoring import format_overs


async def get_match_by_id_or_identifier(session: AsyncSession, id_or_identifier: str) -> Match:
    """Resolve a match by either its public `match_identifier` (e.g. 'demo') or UUID `id`."""
    stmt = select(Match).where(
        or_(
            Match.match_identifier == id_or_identifier,
            Match.id == id_or_identifier,
        )
    )
    result = await session.execute(stmt)
    match = result.scalar_one_or_none()
    if match is None:
        raise NotFoundError(f"Match '{id_or_identifier}' not found")
    return match


def serialize_ball(ball: Ball, match_identifier: str) -> BallOut:
    return BallOut(
        id=ball.id,
        match_id=match_identifier,
        innings_id=ball.innings_id,
        innings=ball.innings_number,
        seq=ball.seq,
        over=ball.over_number,
        ball=ball.ball_number,
        batter=ball.batter,
        bowler=ball.bowler,
        batter_runs=ball.batter_runs,
        extras=ball.extras,
        runs=ball.total_runs,
        totalRuns=ball.innings_total_runs,
        wickets=ball.innings_wickets,
        extra_type=ball.extra_type,
        isLegal=ball.is_legal,
        wicket=ball.wicket,
        dismissal_type=ball.dismissal_type,
        dismissed_batter=ball.dismissed_batter,
        commentary=ball.commentary,
        ai_commentary_status=ball.ai_commentary_status,
        timestamp=ball.timestamp,
    )


def _build_innings_detail(inn: Innings, total_overs: int) -> InningsDetail:
    overs_str = format_overs(inn.legal_balls)
    crr = round((inn.total_runs / (inn.legal_balls / 6)), 2) if inn.legal_balls > 0 else 0.0
    rrr: Optional[float] = None
    if inn.target is not None:
        rem_runs = max(0, inn.target - inn.total_runs)
        rem_balls = max(0, total_overs * 6 - inn.legal_balls)
        if rem_balls > 0 and rem_runs > 0:
            rrr = round(rem_runs / (rem_balls / 6), 2)
        elif rem_runs == 0:
            rrr = 0.0

    summary = None
    if inn.summary_json:
        try:
            summary = json.loads(inn.summary_json)
        except Exception:
            summary = None

    return InningsDetail(
        id=inn.id,
        innings_number=inn.innings_number,
        batting_team=inn.batting_team,
        bowling_team=inn.bowling_team,
        total_runs=inn.total_runs,
        wickets=inn.wickets,
        legal_balls=inn.legal_balls,
        overs=overs_str,
        run_rate=crr,
        required_run_rate=rrr,
        target=inn.target,
        extras_total=inn.extras_total,
        wides=inn.wides,
        no_balls=inn.no_balls,
        byes=inn.byes,
        leg_byes=inn.leg_byes,
        fours=inn.fours,
        sixes=inn.sixes,
        status=inn.status,
        summary=summary,
    )


async def list_matches_summary(session: AsyncSession) -> List[MatchSummaryOut]:
    res = await session.execute(select(Match).order_by(Match.created_at.asc()))
    matches = list(res.scalars().all())
    out: List[MatchSummaryOut] = []
    for m in matches:
        inn_res = await session.execute(
            select(Innings)
            .where(Innings.match_id == m.id)
            .order_by(Innings.innings_number.asc())
        )
        innings_details = [_build_innings_detail(i, m.total_overs) for i in inn_res.scalars().all()]
        out.append(
            MatchSummaryOut(
                id=m.id,
                match_identifier=m.match_identifier,
                title=m.title,
                team_a=m.team_a,
                team_b=m.team_b,
                status=m.status,
                current_innings=m.current_innings,
                total_overs=m.total_overs,
                last_seq=m.last_seq,
                venue=m.venue,
                result_text=m.result_text,
                innings=innings_details,
                created_at=m.created_at,
                updated_at=m.updated_at,
            )
        )
    return out


async def get_match_detail(session: AsyncSession, id_or_identifier: str) -> MatchDetailOut:
    match = await get_match_by_id_or_identifier(session, id_or_identifier)

    inn_res = await session.execute(
        select(Innings)
        .where(Innings.match_id == match.id)
        .order_by(Innings.innings_number.asc())
    )
    innings_rows = list(inn_res.scalars().all())
    innings_details = [_build_innings_detail(i, match.total_overs) for i in innings_rows]

    current_inn = next(
        (i for i in innings_rows if i.innings_number == match.current_innings),
        innings_rows[-1] if innings_rows else None,
    )

    sim_state: Dict[str, Any] = {}
    if match.sim_state_json:
        try:
            sim_state = json.loads(match.sim_state_json)
        except Exception:
            sim_state = {}

    striker = sim_state.get("striker")
    non_striker = sim_state.get("non_striker")
    current_bowler = sim_state.get("current_bowler")

    batting_card: List[BatterStat] = []
    bowling_card: List[BowlerStat] = []
    recent_overs: List[Dict[str, Any]] = []
    recent_balls_out: List[BallOut] = []
    current_over_number = 0

    if current_inn is not None:
        current_over_number = current_inn.legal_balls // 6

        # Efficient SQL aggregation for batting scorecard
        bat_stmt = (
            select(
                Ball.batter,
                func.sum(Ball.batter_runs).label("runs"),
                func.sum(case((Ball.is_legal.is_(True), 1), else_=0)).label("balls"),
                func.sum(case((Ball.batter_runs == 4, 1), else_=0)).label("fours"),
                func.sum(case((Ball.batter_runs == 6, 1), else_=0)).label("sixes"),
                func.max(case((Ball.wicket.is_(True), Ball.dismissal_type), else_=None)).label("dismissal"),
                func.sum(case((Ball.wicket.is_(True), 1), else_=0)).label("is_out"),
            )
            .where(Ball.match_id == match.id, Ball.innings_id == current_inn.id)
            .group_by(Ball.batter)
        )
        bat_rows = (await session.execute(bat_stmt)).all()
        bat_map: Dict[str, BatterStat] = {}
        for r in bat_rows:
            name = r[0]
            runs = int(r[1] or 0)
            balls = int(r[2] or 0)
            fours = int(r[3] or 0)
            sixes = int(r[4] or 0)
            dismissal = r[5]
            is_out = int(r[6] or 0) > 0
            sr = round((runs / balls) * 100, 1) if balls > 0 else 0.0
            bat_map[name] = BatterStat(
                name=name,
                runs=runs,
                balls=balls,
                fours=fours,
                sixes=sixes,
                strike_rate=sr,
                is_striker=(name == striker and not is_out),
                is_on_crease=(name in (striker, non_striker) and not is_out),
                is_out=is_out,
                dismissal=dismissal if is_out else None,
            )

        # Ensure current batters on crease appear even before facing their first ball
        for crease_name in (striker, non_striker):
            if crease_name and crease_name not in bat_map:
                bat_map[crease_name] = BatterStat(
                    name=crease_name,
                    runs=0,
                    balls=0,
                    fours=0,
                    sixes=0,
                    strike_rate=0.0,
                    is_striker=(crease_name == striker),
                    is_on_crease=True,
                    is_out=False,
                )

        # Sort: active crease batters first, then by runs descending
        batting_card = sorted(
            bat_map.values(),
            key=lambda b: (0 if b.is_striker else (1 if b.is_on_crease else 2), -b.runs),
        )

        # Efficient SQL aggregation for bowling scorecard
        bowl_stmt = (
            select(
                Ball.bowler,
                func.sum(case((Ball.is_legal.is_(True), 1), else_=0)).label("legal_balls"),
                func.sum(case((Ball.extra_type.in_(("bye", "legbye")), 0), else_=Ball.total_runs)).label("runs"),
                func.sum(case((Ball.wicket.is_(True), 1), else_=0)).label("wickets"),
            )
            .where(Ball.match_id == match.id, Ball.innings_id == current_inn.id)
            .group_by(Ball.bowler)
        )
        bowl_rows = (await session.execute(bowl_stmt)).all()
        bowl_map: Dict[str, BowlerStat] = {}
        for r in bowl_rows:
            name = r[0]
            l_balls = int(r[1] or 0)
            runs = int(r[2] or 0)
            wkts = int(r[3] or 0)
            econ = round(runs / (l_balls / 6), 2) if l_balls > 0 else 0.0
            bowl_map[name] = BowlerStat(
                name=name,
                overs=format_overs(l_balls),
                legal_balls=l_balls,
                runs=runs,
                wickets=wkts,
                economy=econ,
                is_current=(name == current_bowler),
            )
        if current_bowler and current_bowler not in bowl_map:
            bowl_map[current_bowler] = BowlerStat(
                name=current_bowler,
                overs="0.0",
                legal_balls=0,
                runs=0,
                wickets=0,
                economy=0.0,
                is_current=True,
            )
        bowling_card = sorted(
            bowl_map.values(),
            key=lambda b: (0 if b.is_current else 1, -b.wickets, b.economy),
        )

        # Fetch last 60 balls for recent feed and recent overs breakdown
        recent_stmt = (
            select(Ball)
            .where(Ball.match_id == match.id, Ball.innings_id == current_inn.id)
            .order_by(Ball.seq.desc())
            .limit(60)
        )
        recent_rows = list((await session.execute(recent_stmt)).scalars().all())
        recent_rows_asc = list(reversed(recent_rows))
        recent_balls_out = [serialize_ball(b, match.match_identifier) for b in recent_rows_asc[-30:]]

        overs_grouped: Dict[int, List[Ball]] = defaultdict(list)
        for b in recent_rows_asc:
            overs_grouped[b.over_number].append(b)
        for ov in sorted(overs_grouped.keys(), reverse=True)[:6]:
            o_balls = overs_grouped[ov]
            tokens = []
            for b in o_balls:
                if b.wicket:
                    tokens.append("W")
                elif b.extra_type == "wide":
                    tokens.append(f"{b.extras}wd")
                elif b.extra_type == "noball":
                    tokens.append(f"{b.total_runs}nb")
                elif b.extra_type == "bye":
                    tokens.append(f"{b.extras}b")
                elif b.extra_type == "legbye":
                    tokens.append(f"{b.extras}lb")
                else:
                    tokens.append(str(b.batter_runs))
            recent_overs.append(
                {
                    "over": ov + 1,
                    "over_index": ov,
                    "bowler": o_balls[0].bowler,
                    "runs": sum(b.total_runs for b in o_balls),
                    "wickets": sum(1 for b in o_balls if b.wicket),
                    "balls": tokens,
                }
            )

    partnership = {
        "runs": int(sim_state.get("partnership_runs", 0)),
        "balls": int(sim_state.get("partnership_balls", 0)),
        "batters": [n for n in (striker, non_striker) if n],
    }

    return MatchDetailOut(
        id=match.id,
        match_identifier=match.match_identifier,
        title=match.title,
        team_a=match.team_a,
        team_b=match.team_b,
        status=match.status,
        current_innings=match.current_innings,
        total_overs=match.total_overs,
        last_seq=match.last_seq,
        venue=match.venue,
        result_text=match.result_text,
        innings=innings_details,
        created_at=match.created_at,
        updated_at=match.updated_at,
        batting_scorecard=batting_card,
        bowling_scorecard=bowling_card,
        current_partnership=partnership,
        recent_overs=recent_overs,
        recent_balls=recent_balls_out,
        current_over_number=current_over_number,
        current_striker=striker,
        current_non_striker=non_striker,
        current_bowler=current_bowler,
    )


async def get_balls_since(
    session: AsyncSession,
    id_or_identifier: str,
    since: int = 0,
    limit: int = 1000,
) -> List[BallOut]:
    match = await get_match_by_id_or_identifier(session, id_or_identifier)
    stmt = (
        select(Ball)
        .where(Ball.match_id == match.id, Ball.seq > max(0, since))
        .order_by(Ball.seq.asc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).scalars().all()
    return [serialize_ball(b, match.match_identifier) for b in rows]
