import json
from typing import Any, Dict, List

from app.ai.gemini_client import gemini_client

SUMMARY_SYSTEM_INSTRUCTION = (
    "Summarize a cricket innings using ONLY the verified JSON statistics provided. "
    "Return valid JSON with key 'highlights' containing an array of exactly 3 short factual strings. "
    "Never invent statistics or events."
)


async def generate_innings_summary(
    batting_team: str,
    bowling_team: str,
    total_runs: int,
    wickets: int,
    overs: str,
    top_scorer: Dict[str, Any] | None,
    best_bowler: Dict[str, Any] | None,
    fours: int,
    sixes: int,
) -> Dict[str, Any]:
    """Generate a grounded innings summary (with deterministic fallback)."""
    highlights: List[str] = [
        f"{batting_team} posted {total_runs}/{wickets} in {overs} overs against {bowling_team}.",
    ]
    if top_scorer:
        highlights.append(
            f"Top scorer: {top_scorer['name']} with {top_scorer['runs']} runs off {top_scorer['balls']} balls."
        )
    else:
        highlights.append(f"Team hit {fours} fours and {sixes} sixes.")
    if best_bowler:
        highlights.append(
            f"Best bowler: {best_bowler['name']} taking {best_bowler['wickets']} wicket(s) for {best_bowler['runs']} runs."
        )
    else:
        highlights.append(f"Innings included {fours} fours and {sixes} sixes.")

    summary: Dict[str, Any] = {
        "batting_team": batting_team,
        "bowling_team": bowling_team,
        "total_runs": total_runs,
        "wickets": wickets,
        "overs": overs,
        "top_scorer": top_scorer,
        "best_bowler": best_bowler,
        "fours": fours,
        "sixes": sixes,
        "highlights": highlights[:3],
        "source": "deterministic",
    }

    if gemini_client.is_configured:
        prompt = f"Verified innings stats:\n{json.dumps(summary, ensure_ascii=False)}"
        raw = await gemini_client.generate_text(
            prompt=prompt,
            system_instruction=SUMMARY_SYSTEM_INSTRUCTION,
            temperature=0.2,
        )
        if raw:
            try:
                cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                parsed = json.loads(cleaned)
                ai_highlights = parsed.get("highlights")
                if isinstance(ai_highlights, list) and len(ai_highlights) >= 1:
                    summary["highlights"] = [str(h) for h in ai_highlights[:3]]
                    summary["source"] = "ai"
            except Exception:
                pass

    return summary
