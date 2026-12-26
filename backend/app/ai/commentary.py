from typing import Any, Dict, Tuple

from app.ai.gemini_client import gemini_client

COMMENTARY_SYSTEM_INSTRUCTION = (
    "You are a concise cricket ball-by-ball commentator. "
    "Describe ONLY the exact delivery facts provided in the prompt in one short sentence (max 22 words). "
    "Do NOT invent match events, fabricated statistics, player emotions, crowd reactions, or historical facts."
)


def deterministic_commentary(ball_data: Dict[str, Any]) -> str:
    """Produce accurate, factual deterministic commentary for a single delivery."""
    batter = ball_data.get("batter", "Batter")
    bowler = ball_data.get("bowler", "Bowler")
    batter_runs = int(ball_data.get("batter_runs", 0))
    extras = int(ball_data.get("extras", 0))
    total_runs = int(ball_data.get("total_runs", batter_runs + extras))
    extra_type = ball_data.get("extra_type")
    wicket = bool(ball_data.get("wicket", False))
    dismissal_type = ball_data.get("dismissal_type") or "out"
    over = int(ball_data.get("over_number", 0))
    ball = int(ball_data.get("ball_number", 1))
    tag = f"{over}.{ball}"

    if wicket:
        return f"{tag} WICKET! {batter} is dismissed ({dismissal_type}) off {bowler}."

    if extra_type == "wide":
        if total_runs > 1:
            return f"{tag} Wide from {bowler}, {total_runs} runs added as extras."
        return f"{tag} Wide ball from {bowler}, 1 extra run added."

    if extra_type == "noball":
        if batter_runs > 0:
            return f"{tag} No-ball from {bowler}; {batter} scores {batter_runs} run(s) ({total_runs} total)."
        return f"{tag} No-ball from {bowler}, 1 extra run added."

    if extra_type == "bye":
        return f"{tag} {extras} bye(s) off {bowler} to {batter}."

    if extra_type == "legbye":
        return f"{tag} {extras} leg-bye(s) off {bowler} to {batter}."

    if batter_runs == 0:
        return f"{tag} Dot ball — {bowler} to {batter}, no run."
    if batter_runs == 1:
        return f"{tag} {batter} takes a single off {bowler}."
    if batter_runs == 2:
        return f"{tag} {batter} pushes for two runs off {bowler}."
    if batter_runs == 3:
        return f"{tag} {batter} runs three off {bowler}."
    if batter_runs == 4:
        return f"{tag} FOUR! {batter} sends {bowler} to the boundary."
    if batter_runs == 6:
        return f"{tag} SIX! {batter} clears the rope off {bowler}."

    return f"{tag} {batter} scores {total_runs} run(s) off {bowler}."


async def generate_ai_commentary(ball_data: Dict[str, Any]) -> Tuple[str, str]:
    """
    Generate one short grounded commentary line for a single delivery.
    Returns (commentary_text, status) where status is 'ai' or 'fallback'.
    """
    fallback = deterministic_commentary(ball_data)
    if not gemini_client.is_configured:
        return fallback, "fallback"

    prompt = (
        f"Delivery data only:\n"
        f"- Over.Ball: {ball_data.get('over_number', 0)}.{ball_data.get('ball_number', 1)}\n"
        f"- Bowler: {ball_data.get('bowler')}\n"
        f"- Batter: {ball_data.get('batter')}\n"
        f"- Batter runs: {ball_data.get('batter_runs', 0)}\n"
        f"- Extras: {ball_data.get('extras', 0)} (type: {ball_data.get('extra_type') or 'none'})\n"
        f"- Total runs on ball: {ball_data.get('total_runs', 0)}\n"
        f"- Legal delivery: {ball_data.get('is_legal', True)}\n"
        f"- Wicket: {ball_data.get('wicket', False)} (dismissal: {ball_data.get('dismissal_type') or 'none'})\n"
        f"Write exactly one short factual commentary sentence."
    )

    text = await gemini_client.generate_text(
        prompt=prompt,
        system_instruction=COMMENTARY_SYSTEM_INSTRUCTION,
        temperature=0.25,
    )
    if not text:
        return fallback, "fallback"

    # Keep strictly one concise line
    line = " ".join(text.splitlines()).strip()
    if len(line) > 220:
        line = line[:217].rstrip() + "..."
    return line, "ai"
