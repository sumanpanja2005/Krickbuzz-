import pytest

from app.database.connection import AsyncSessionLocal
from app.simulator.engine import simulate_one_ball
from app.simulator.scoring import DeliveryOutcome


@pytest.mark.asyncio
async def test_simulation_scoring_legal_balls_and_extras(client):
    async with AsyncSessionLocal() as session:
        # 1. Legal 4
        e1 = await simulate_one_ball(
            session, "demo",
            forced_outcome=DeliveryOutcome(4, 0, 4, None, True, False, None),
            broadcast=False,
        )
        assert e1["seq"] == 1 and e1["totalRuns"] == 4 and e1["isLegal"] is True

        # 2. Wide (not legal, +1 extra, total=5, legal_balls stays 1)
        e2 = await simulate_one_ball(
            session, "demo",
            forced_outcome=DeliveryOutcome(0, 1, 1, "wide", False, False, None),
            broadcast=False,
        )
        assert e2["seq"] == 2 and e2["totalRuns"] == 5 and e2["isLegal"] is False

        # 3. No-ball with boundary (not legal, 1+4=5 runs, total=10)
        e3 = await simulate_one_ball(
            session, "demo",
            forced_outcome=DeliveryOutcome(4, 1, 5, "noball", False, False, None),
            broadcast=False,
        )
        assert e3["seq"] == 3 and e3["totalRuns"] == 10 and e3["isLegal"] is False

        # 4. Wicket (legal ball #2)
        e4 = await simulate_one_ball(
            session, "demo",
            forced_outcome=DeliveryOutcome(0, 0, 0, None, True, True, "bowled"),
            broadcast=False,
        )
        assert e4["seq"] == 4 and e4["wicket"] is True and e4["wickets"] == 1

        # 5-8. Complete over 0 (4 more legal dot balls -> 6 legal balls total = 1.0 overs)
        for i in range(4):
            ev = await simulate_one_ball(
                session, "demo",
                forced_outcome=DeliveryOutcome(0, 0, 0, None, True, False, None),
                broadcast=False,
            )
            assert ev["seq"] == 5 + i

    # Verify REST match detail
    detail = (await client.get("/api/matches/demo")).json()
    inn = detail["innings"][0]
    assert inn["total_runs"] == 10
    assert inn["wickets"] == 1
    assert inn["legal_balls"] == 6
    assert inn["overs"] == "1.0"
    assert inn["extras_total"] == 2
    assert inn["wides"] == 1
    assert inn["no_balls"] == 1
    assert inn["fours"] == 2

    # Verify balls?since=3 ordering
    balls_resp = await client.get("/api/matches/demo/balls?since=3")
    assert balls_resp.status_code == 200
    balls = balls_resp.json()["balls"]
    assert [b["seq"] for b in balls] == [4, 5, 6, 7, 8]
