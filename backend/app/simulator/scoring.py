import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

DEFAULT_ROSTERS: Dict[str, Dict[str, List[str]]] = {
    "Mumbai Strikers": {
        "batters": [
            "R. Sharma", "I. Kishan", "S. Yadav", "T. Varma", "H. Pandya",
            "T. David", "N. Dhir", "R. Shepherd", "P. Chawla", "J. Bumrah", "T. Boult",
        ],
        "bowlers": ["J. Bumrah", "T. Boult", "H. Pandya", "P. Chawla", "R. Shepherd"],
    },
    "Bengaluru Challengers": {
        "batters": [
            "V. Kohli", "F. du Plessis", "R. Patidar", "G. Maxwell", "C. Green",
            "D. Karthik", "M. Lomror", "S. Sharma", "M. Siraj", "L. Ferguson", "Y. Dayal",
        ],
        "bowlers": ["M. Siraj", "L. Ferguson", "Y. Dayal", "G. Maxwell", "C. Green"],
    },
    "Chennai Kings": {
        "batters": [
            "R. Gaikwad", "D. Conway", "A. Rahane", "D. Mitchell", "S. Dube",
            "R. Jadeja", "MS Dhoni", "S. Thakur", "D. Chahar", "M. Pathirana", "M. Theekshana",
        ],
        "bowlers": ["D. Chahar", "M. Pathirana", "R. Jadeja", "M. Theekshana", "S. Thakur"],
    },
    "Delhi Capitals": {
        "batters": [
            "D. Warner", "P. Shaw", "M. Marsh", "R. Pant", "T. Stubbs",
            "A. Patel", "L. Yadav", "K. Yadav", "A. Nortje", "K. Ahmed", "M. Kumar",
        ],
        "bowlers": ["A. Nortje", "K. Ahmed", "K. Yadav", "A. Patel", "M. Kumar"],
    },
}

DISMISSAL_TYPES = ["caught", "bowled", "lbw", "caught", "run out", "stumped"]


def format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def get_team_roster(team_name: str) -> Dict[str, List[str]]:
    if team_name in DEFAULT_ROSTERS:
        return DEFAULT_ROSTERS[team_name]
    short = team_name.split()[0][:3].upper()
    batters = [f"{short} Batter {i}" for i in range(1, 12)]
    bowlers = [f"{short} Bowler {i}" for i in range(1, 6)]
    return {"batters": batters, "bowlers": bowlers}


def initial_sim_state(batting_team: str, bowling_team: str, cycle: int = 1) -> Dict[str, Any]:
    bat_roster = get_team_roster(batting_team)["batters"]
    bowl_roster = get_team_roster(bowling_team)["bowlers"]
    return {
        "cycle": cycle,
        "bat_roster": bat_roster,
        "bowl_roster": bowl_roster,
        "striker": bat_roster[0],
        "non_striker": bat_roster[1],
        "next_batter_idx": 2,
        "current_bowler": bowl_roster[0],
        "last_bowler": None,
        "bowler_idx": 0,
        "partnership_runs": 0,
        "partnership_balls": 0,
    }


@dataclass
class DeliveryOutcome:
    batter_runs: int
    extras: int
    total_runs: int
    extra_type: Optional[str]
    is_legal: bool
    wicket: bool
    dismissal_type: Optional[str]


def generate_delivery_outcome(rng: Optional[random.Random] = None) -> DeliveryOutcome:
    """
    Sample a realistic T20 delivery outcome.
    Weights mirror realistic cricket distributions (~135-175 runs in 20 overs, ~5-7 wickets).
    """
    r = rng or random
    roll = r.random()

    # Extras (~8% total)
    if roll < 0.035:
        extra_runs = 2 if r.random() < 0.12 else 1
        return DeliveryOutcome(0, extra_runs, extra_runs, "wide", False, False, None)
    if roll < 0.055:
        bat_runs = r.choices([0, 1, 4], weights=[55, 30, 15], k=1)[0]
        return DeliveryOutcome(bat_runs, 1, 1 + bat_runs, "noball", False, False, None)
    if roll < 0.068:
        b_runs = r.choices([1, 2], weights=[80, 20], k=1)[0]
        return DeliveryOutcome(0, b_runs, b_runs, "bye", True, False, None)
    if roll < 0.082:
        lb_runs = r.choices([1, 2], weights=[85, 15], k=1)[0]
        return DeliveryOutcome(0, lb_runs, lb_runs, "legbye", True, False, None)

    # Wicket (~4.8%)
    if roll < 0.130:
        d_type = r.choice(DISMISSAL_TYPES)
        return DeliveryOutcome(0, 0, 0, None, True, True, d_type)

    # Legal scoring shots / dots
    bat_runs = r.choices(
        [0, 1, 2, 3, 4, 6],
        weights=[34, 35, 9, 2, 13, 7],
        k=1,
    )[0]
    return DeliveryOutcome(bat_runs, 0, bat_runs, None, True, False, None)


def apply_delivery_to_state(
    state: Dict[str, Any],
    outcome: DeliveryOutcome,
    legal_balls_after: int,
    wickets_after: int,
) -> tuple[Dict[str, Any], str, str, Optional[str]]:
    """
    Advance striker, non-striker, bowler, and partnership state.
    Returns (updated_state, batter_who_faced, bowler_who_bowled, dismissed_batter).
    """
    striker = state["striker"]
    non_striker = state["non_striker"]
    bowler = state["current_bowler"]
    dismissed: Optional[str] = None

    state["partnership_runs"] = int(state.get("partnership_runs", 0)) + outcome.total_runs
    if outcome.is_legal:
        state["partnership_balls"] = int(state.get("partnership_balls", 0)) + 1

    if outcome.wicket:
        dismissed = striker
        state["partnership_runs"] = 0
        state["partnership_balls"] = 0
        next_idx = int(state.get("next_batter_idx", 2))
        roster = state["bat_roster"]
        if wickets_after < 10 and next_idx < len(roster):
            state["striker"] = roster[next_idx]
            state["next_batter_idx"] = next_idx + 1
    else:
        # Rotate strike on odd batter runs or odd byes/leg-byes
        runs_for_strike = outcome.batter_runs if outcome.extra_type in (None, "noball") else outcome.extras
        if outcome.extra_type != "wide" and runs_for_strike % 2 == 1:
            state["striker"], state["non_striker"] = state["non_striker"], state["striker"]

    # End of over: swap strike and change bowler (never repeat previous over's bowler)
    if outcome.is_legal and legal_balls_after > 0 and legal_balls_after % 6 == 0:
        state["striker"], state["non_striker"] = state["non_striker"], state["striker"]
        bowl_roster = state["bowl_roster"]
        if len(bowl_roster) > 1:
            next_bowl_idx = (int(state.get("bowler_idx", 0)) + 1) % len(bowl_roster)
            state["last_bowler"] = bowler
            state["bowler_idx"] = next_bowl_idx
            state["current_bowler"] = bowl_roster[next_bowl_idx]

    return state, striker, bowler, dismissed
