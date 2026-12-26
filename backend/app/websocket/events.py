from datetime import datetime, timezone
from typing import Any, Dict

from app.models.ball import Ball
from app.models.chat_message import ChatMessage
from app.models.user import User


def format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def build_ball_event(ball: Ball, match_identifier: str, legal_balls: int | None = None) -> Dict[str, Any]:
    """Serialize a persisted Ball row into the canonical WebSocket ball event."""
    ts = ball.timestamp.isoformat() if isinstance(ball.timestamp, datetime) else str(ball.timestamp)
    event: Dict[str, Any] = {
        "type": "ball",
        "seq": ball.seq,
        "matchId": match_identifier,
        "innings": ball.innings_number,
        "over": ball.over_number,
        "ball": ball.ball_number,
        "runs": ball.total_runs,
        "totalRuns": ball.innings_total_runs,
        "wickets": ball.innings_wickets,
        "isLegal": ball.is_legal,
        "wicket": ball.wicket,
        "commentary": ball.commentary,
        "batter": ball.batter,
        "bowler": ball.bowler,
        "batterRuns": ball.batter_runs,
        "extras": ball.extras,
        "extraType": ball.extra_type,
        "dismissalType": ball.dismissal_type,
        "dismissedBatter": ball.dismissed_batter,
        "aiCommentaryStatus": ball.ai_commentary_status,
        "timestamp": ts,
    }
    if legal_balls is not None:
        event["overs"] = format_overs(legal_balls)
        event["legalBalls"] = legal_balls
    return event


def build_commentary_update_event(
    match_identifier: str,
    seq: int,
    commentary: str,
    status: str = "ai",
) -> Dict[str, Any]:
    return {
        "type": "commentary_update",
        "matchId": match_identifier,
        "seq": seq,
        "commentary": commentary,
        "aiCommentaryStatus": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def build_chat_event(msg: ChatMessage, user: User, match_identifier: str) -> Dict[str, Any]:
    ts = msg.timestamp.isoformat() if isinstance(msg.timestamp, datetime) else str(msg.timestamp)
    return {
        "type": "chat",
        "matchId": match_identifier,
        "message": {
            "id": msg.id,
            "user_id": user.id,
            "user_name": user.name,
            "user_avatar": user.avatar,
            "match_id": match_identifier,
            "text": msg.text,
            "moderation_status": msg.moderation_status,
            "timestamp": ts,
        },
    }


def build_leaderboard_update_event(
    match_identifier: str,
    innings: int,
    over_number: int,
    actual_runs: int,
    scored_count: int,
) -> Dict[str, Any]:
    return {
        "type": "leaderboard_update",
        "matchId": match_identifier,
        "innings": innings,
        "over": over_number,
        "actualRuns": actual_runs,
        "scoredCount": scored_count,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def build_match_state_event(
    match_identifier: str,
    status: str,
    current_innings: int,
    last_seq: int,
    result_text: str | None = None,
    summary: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    return {
        "type": "match_state",
        "matchId": match_identifier,
        "status": status,
        "currentInnings": current_innings,
        "lastSeq": last_seq,
        "resultText": result_text,
        "summary": summary,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
