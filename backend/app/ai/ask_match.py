import json
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import gemini_client
from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match

UNSUPPORTED_REFUSAL = "I don't have enough verified match data to answer that question."

ASK_SYSTEM_INSTRUCTION = (
    "You are Krikbuzz Live's verified cricket match assistant. "
    "Answer the user's question concisely using ONLY the verified database facts provided in the context. "
    "NEVER invent, extrapolate, or assume missing facts. "
    f"If the context does not directly answer the question, reply EXACTLY with: {UNSUPPORTED_REFUSAL}"
)


def _format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def _classify_intent(question: str) -> str:
    q = question.lower().strip()
    if any(k in q for k in ("top scorer", "highest scorer", "most runs", "leading run", "best batter", "best batsman")):
        return "top_scorer"
    if any(k in q for k in ("best bowler", "most wickets", "leading wicket", "top bowler", "highest wicket")):
        return "best_bowler"
    if any(k in q for k in ("current bowler", "who is bowling", "bowling now")):
        return "current_bowler"
    if any(k in q for k in ("current batter", "current batsman", "on strike", "striker", "who is batting", "at the crease")):
        return "current_batters"
    if any(k in q for k in ("previous over", "last over", "recent over", "what happened in")):
        return "previous_over"
    if any(k in q for k in ("run rate", "crr", "rrr", "required rate", "scoring rate")):
        return "run_rate"
    if any(k in q for k in ("wicket", "wickets fallen", "how many out", "dismissal")):
        return "wickets"
    if any(k in q for k in ("extra", "wide", "no-ball", "no ball", "bye")):
        return "extras"
    if any(k in q for k in ("four", "six", "boundar")):
        return "boundaries"
    if any(k in q for k in ("score", "how many runs", "total runs", "overs", "target", "status", "match")):
        return "score"
    if any(k in q for k in ("who is playing", "teams", "versus", "vs")):
        return "teams"
    return "unsupported"


async def _gather_verified_facts(
    session: AsyncSession,
    match: Match,
    intent: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Query PostgreSQL using SQL aggregations to build verified match facts and
    a deterministic grounded answer string.
    """
    innings_res = await session.execute(
        select(Innings)
        .where(Innings.match_id == match.id)
        .order_by(Innings.innings_number.asc())
    )
    innings_rows = list(innings_res.scalars().all())
    if not innings_rows:
        return None, None

    current_inn = next(
        (i for i in innings_rows if i.innings_number == match.current_innings),
        innings_rows[-1],
    )

    ball_count_res = await session.execute(
        select(func.count(Ball.id)).where(Ball.match_id == match.id)
    )
    total_balls_recorded = int(ball_count_res.scalar() or 0)

    if intent == "teams":
        facts = {
            "team_a": match.team_a,
            "team_b": match.team_b,
            "status": match.status,
            "venue": match.venue,
        }
        return facts, f"{match.team_a} vs {match.team_b} (status: {match.status})."

    if total_balls_recorded == 0 and intent not in ("score", "wickets", "run_rate", "extras", "boundaries"):
        return None, None

    if intent == "top_scorer":
        from sqlalchemy import case
        stmt = (
            select(
                Ball.batter,
                func.sum(Ball.batter_runs).label("runs"),
                func.sum(case((Ball.is_legal.is_(True), 1), else_=0)).label("balls"),
            )
            .where(Ball.match_id == match.id, Ball.innings_id == current_inn.id)
            .group_by(Ball.batter)
            .order_by(desc("runs"))
            .limit(3)
        )
        rows = (await session.execute(stmt)).all()
        if not rows:
            return None, None
        top = rows[0]
        top_list = [{"batter": r[0], "runs": int(r[1] or 0), "balls": int(r[2] or 0)} for r in rows]
        facts = {"innings": current_inn.innings_number, "batting_team": current_inn.batting_team, "top_scorers": top_list}
        return facts, (
            f"The top scorer in innings {current_inn.innings_number} ({current_inn.batting_team}) is "
            f"{top[0]} with {int(top[1] or 0)} runs off {int(top[2] or 0)} balls."
        )

    if intent == "best_bowler":
        from sqlalchemy import case
        stmt = (
            select(
                Ball.bowler,
                func.sum(case((Ball.wicket.is_(True), 1), else_=0)).label("wkts"),
                func.sum(case((Ball.extra_type.in_(("bye", "legbye")), 0), else_=Ball.total_runs)).label("runs"),
                func.sum(case((Ball.is_legal.is_(True), 1), else_=0)).label("legal_balls"),
            )
            .where(Ball.match_id == match.id, Ball.innings_id == current_inn.id)
            .group_by(Ball.bowler)
            .order_by(desc("wkts"), "runs")
            .limit(3)
        )
        rows = (await session.execute(stmt)).all()
        if not rows:
            return None, None
        top = rows[0]
        overs = _format_overs(int(top[3] or 0))
        facts = {
            "innings": current_inn.innings_number,
            "bowling_team": current_inn.bowling_team,
            "best_bowlers": [
                {"bowler": r[0], "wickets": int(r[1] or 0), "runs": int(r[2] or 0), "overs": _format_overs(int(r[3] or 0))}
                for r in rows
            ],
        }
        return facts, (
            f"The best bowler in innings {current_inn.innings_number} ({current_inn.bowling_team}) is "
            f"{top[0]} with {int(top[1] or 0)} wicket(s) for {int(top[2] or 0)} runs in {overs} overs."
        )

    if intent in ("current_bowler", "current_batters"):
        last_ball_res = await session.execute(
            select(Ball)
            .where(Ball.match_id == match.id, Ball.innings_id == current_inn.id)
            .order_by(Ball.seq.desc())
            .limit(1)
        )
        last_ball = last_ball_res.scalar_one_or_none()
        sim_state: Dict[str, Any] = {}
        if match.sim_state_json:
            try:
                sim_state = json.loads(match.sim_state_json)
            except Exception:
                sim_state = {}
        if intent == "current_bowler":
            bowler = sim_state.get("current_bowler") or (last_ball.bowler if last_ball else None)
            if not bowler:
                return None, None
            return {"current_bowler": bowler, "innings": current_inn.innings_number}, (
                f"The current bowler is {bowler}."
            )
        striker = sim_state.get("striker") or (last_ball.batter if last_ball else None)
        non_striker = sim_state.get("non_striker")
        if not striker:
            return None, None
        facts = {"striker": striker, "non_striker": non_striker}
        if non_striker:
            return facts, f"{striker} is on strike with {non_striker} at the non-striker's end."
        return facts, f"{striker} is currently on strike."

    if intent == "previous_over":
        current_over = current_inn.legal_balls // 6
        target_over = current_over - 1 if current_over > 0 else 0
        balls_res = await session.execute(
            select(Ball)
            .where(
                Ball.match_id == match.id,
                Ball.innings_id == current_inn.id,
                Ball.over_number == target_over,
            )
            .order_by(Ball.seq.asc())
        )
        over_balls = list(balls_res.scalars().all())
        if not over_balls:
            return None, None
        runs = sum(b.total_runs for b in over_balls)
        wkts = sum(1 for b in over_balls if b.wicket)
        bowler = over_balls[0].bowler
        tokens = [
            "W" if b.wicket else (f"{b.extras}wd" if b.extra_type == "wide" else (f"{b.total_runs}nb" if b.extra_type == "noball" else str(b.total_runs)))
            for b in over_balls
        ]
        facts = {
            "over_number": target_over + 1,
            "bowler": bowler,
            "runs": runs,
            "wickets": wkts,
            "deliveries": tokens,
        }
        return facts, (
            f"In over {target_over + 1} bowled by {bowler}, {runs} run(s) were scored "
            f"with {wkts} wicket(s): {' '.join(tokens)}."
        )

    if intent == "run_rate":
        overs = _format_overs(current_inn.legal_balls)
        crr = (current_inn.total_runs / (current_inn.legal_balls / 6)) if current_inn.legal_balls > 0 else 0.0
        facts: Dict[str, Any] = {
            "innings": current_inn.innings_number,
            "batting_team": current_inn.batting_team,
            "total_runs": current_inn.total_runs,
            "overs": overs,
            "current_run_rate": round(crr, 2),
        }
        answer = f"{current_inn.batting_team}'s current run rate is {crr:.2f} ({current_inn.total_runs}/{current_inn.wickets} in {overs} overs)."
        if current_inn.target is not None:
            rem_runs = max(0, current_inn.target - current_inn.total_runs)
            rem_balls = max(0, match.total_overs * 6 - current_inn.legal_balls)
            if rem_balls > 0:
                rrr = rem_runs / (rem_balls / 6)
                facts["required_run_rate"] = round(rrr, 2)
                facts["target"] = current_inn.target
                answer += f" Required run rate is {rrr:.2f} to chase {current_inn.target}."
        return facts, answer

    if intent == "wickets":
        facts = {
            "innings": current_inn.innings_number,
            "batting_team": current_inn.batting_team,
            "wickets": current_inn.wickets,
            "overs": _format_overs(current_inn.legal_balls),
        }
        return facts, (
            f"{current_inn.wickets} wicket(s) have fallen in innings {current_inn.innings_number} "
            f"({current_inn.batting_team} {current_inn.total_runs}/{current_inn.wickets} in {facts['overs']} overs)."
        )

    if intent == "extras":
        facts = {
            "innings": current_inn.innings_number,
            "extras_total": current_inn.extras_total,
            "wides": current_inn.wides,
            "no_balls": current_inn.no_balls,
            "byes": current_inn.byes,
            "leg_byes": current_inn.leg_byes,
        }
        return facts, (
            f"There have been {current_inn.extras_total} extras in innings {current_inn.innings_number}: "
            f"{current_inn.wides} wide(s), {current_inn.no_balls} no-ball(s), "
            f"{current_inn.byes} bye(s), {current_inn.leg_byes} leg-bye(s)."
        )

    if intent == "boundaries":
        facts = {
            "innings": current_inn.innings_number,
            "fours": current_inn.fours,
            "sixes": current_inn.sixes,
        }
        return facts, (
            f"{current_inn.batting_team} have hit {current_inn.fours} four(s) and {current_inn.sixes} six(es) "
            f"in innings {current_inn.innings_number}."
        )

    if intent == "score":
        overs = _format_overs(current_inn.legal_balls)
        facts = {
            "team_a": match.team_a,
            "team_b": match.team_b,
            "status": match.status,
            "innings": current_inn.innings_number,
            "batting_team": current_inn.batting_team,
            "total_runs": current_inn.total_runs,
            "wickets": current_inn.wickets,
            "overs": overs,
            "target": current_inn.target,
        }
        answer = (
            f"{current_inn.batting_team} are {current_inn.total_runs}/{current_inn.wickets} "
            f"in {overs} overs (innings {current_inn.innings_number})."
        )
        if current_inn.target is not None:
            answer += f" Target: {current_inn.target}."
        return facts, answer

    return None, None


async def answer_match_question(
    session: AsyncSession,
    match: Match,
    question: str,
) -> Tuple[str, bool, str]:
    """
    Answer a fan's question using ONLY verified database records.
    Returns (answer, grounded, source).
    """
    intent = _classify_intent(question)
    if intent == "unsupported":
        return UNSUPPORTED_REFUSAL, False, "refusal"

    facts, fallback_answer = await _gather_verified_facts(session, match, intent)
    if not facts or not fallback_answer:
        return UNSUPPORTED_REFUSAL, False, "refusal"

    if not gemini_client.is_configured:
        return fallback_answer, True, "database"

    prompt = (
        f"Verified database facts (JSON):\n{json.dumps(facts, ensure_ascii=False)}\n\n"
        f"Question: {question}\n"
        f"Answer in one or two concise sentences using only the facts above."
    )
    ai_answer = await gemini_client.generate_text(
        prompt=prompt,
        system_instruction=ASK_SYSTEM_INSTRUCTION,
        temperature=0.0,
    )
    if not ai_answer:
        return fallback_answer, True, "database"

    return ai_answer, True, "ai+database"
