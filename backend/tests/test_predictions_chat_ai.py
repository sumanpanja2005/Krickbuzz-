import pytest

from app.database.connection import AsyncSessionLocal
from app.simulator.engine import simulate_one_ball
from app.simulator.scoring import DeliveryOutcome


@pytest.mark.asyncio
async def test_predictions_locking_scoring_and_leaderboard(client, fan_auth):
    # Second user
    bob_resp = await client.post(
        "/api/auth/signup",
        json={"name": "Bob Fan", "email": "bob@example.com", "password": "password123"},
    )
    bob_headers = {"Authorization": f"Bearer {bob_resp.json()['token']}"}

    # Third user
    cara_resp = await client.post(
        "/api/auth/signup",
        json={"name": "Cara Fan", "email": "cara@example.com", "password": "password123"},
    )
    cara_headers = {"Authorization": f"Bearer {cara_resp.json()['token']}"}

    # Predict over 0 before it starts:
    # Alice predicts 6-10 (exact when actual=8 -> 10 pts)
    p1 = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 0, "bucket": "6-10"},
        headers=fan_auth["headers"],
    )
    assert p1.status_code == 201

    # Duplicate prediction rejected (409)
    p_dup = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 0, "bucket": "0-5"},
        headers=fan_auth["headers"],
    )
    assert p_dup.status_code == 409

    # Bob predicts 11+ (adjacent to 6-10 -> 3 pts)
    p2 = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 0, "bucket": "11+"},
        headers=bob_headers,
    )
    assert p2.status_code == 201

    # Simulate 1 ball (2 runs) -> over 0 is now locked!
    async with AsyncSessionLocal() as session:
        await simulate_one_ball(
            session, "demo",
            forced_outcome=DeliveryOutcome(2, 0, 2, None, True, False, None),
            broadcast=False,
        )

    # Cara tries to predict over 0 after it started -> locked (400)
    p_late = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 0, "bucket": "0-5"},
        headers=cara_headers,
    )
    assert p_late.status_code == 400

    # Finish over 0 with total 8 runs (2 + 6 singles = 8 -> bucket 6-10)
    async with AsyncSessionLocal() as session:
        for _ in range(5):
            # 1+1+1+1+2 = 6 more -> total 8 runs
            pass
        for r in (1, 1, 1, 1, 2):
            await simulate_one_ball(
                session, "demo",
                forced_outcome=DeliveryOutcome(r, 0, r, None, True, False, None),
                broadcast=False,
            )

    lb_resp = await client.get("/api/matches/demo/leaderboard", headers=fan_auth["headers"])
    assert lb_resp.status_code == 200
    lb = lb_resp.json()
    assert len(lb["leaderboard"]) == 2
    assert lb["leaderboard"][0]["name"] == "Alice Fan"
    assert lb["leaderboard"][0]["total_points"] == 10
    assert lb["leaderboard"][0]["correct_predictions"] == 1
    assert lb["leaderboard"][1]["name"] == "Bob Fan"
    assert lb["leaderboard"][1]["total_points"] == 3
    assert lb["user_rank"]["rank"] == 1


@pytest.mark.asyncio
async def test_chat_moderation_and_rate_limit(client, fan_auth):
    # Abusive message rejected with HTTP 422
    bad = await client.post(
        "/api/matches/demo/chat",
        json={"text": "You are a fucking idiot"},
        headers=fan_auth["headers"],
    )
    assert bad.status_code == 422

    # Reset rate limiter? No, rejected message counted; send 4 valid ones should succeed
    for i in range(4):
        ok = await client.post(
            "/api/matches/demo/chat",
            json={"text": f"Great shot #{i+1}!"},
            headers=fan_auth["headers"],
        )
        assert ok.status_code == 201

    # 6th message within 10s must hit 429
    rl = await client.post(
        "/api/matches/demo/chat",
        json={"text": "Too fast!"},
        headers=fan_auth["headers"],
    )
    assert rl.status_code == 429

    # History returns only accepted messages
    hist = await client.get("/api/matches/demo/chat")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 4


@pytest.mark.asyncio
async def test_ask_the_match_and_ai_fallbacks(client):
    from app.ai.ask_match import UNSUPPORTED_REFUSAL
    from app.ai.commentary import generate_ai_commentary

    # Populate 2 balls
    async with AsyncSessionLocal() as session:
        await simulate_one_ball(
            session, "demo",
            forced_outcome=DeliveryOutcome(6, 0, 6, None, True, False, None),
            broadcast=False,
        )
        await simulate_one_ball(
            session, "demo",
            forced_outcome=DeliveryOutcome(0, 0, 0, None, True, True, "caught"),
            broadcast=False,
        )

    # Top scorer grounded query
    ans_top = await client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"})
    assert ans_top.status_code == 200
    assert "6 runs" in ans_top.json()["answer"]
    assert ans_top.json()["grounded"] is True

    # Wickets grounded query
    ans_wkts = await client.post("/api/matches/demo/ask", json={"question": "How many wickets have fallen?"})
    assert ans_wkts.status_code == 200
    assert "1 wicket" in ans_wkts.json()["answer"]

    # Unsupported question refusal
    ans_unk = await client.post("/api/matches/demo/ask", json={"question": "What will the weather be tomorrow?"})
    assert ans_unk.status_code == 200
    assert ans_unk.json()["answer"] == UNSUPPORTED_REFUSAL
    assert ans_unk.json()["grounded"] is False

    # Commentary fallback when no API key is configured
    line, status = await generate_ai_commentary(
        {"over_number": 0, "ball_number": 1, "batter": "R. Sharma", "bowler": "M. Siraj", "batter_runs": 4, "extras": 0, "total_runs": 4}
    )
    assert status == "fallback"
    assert "FOUR" in line
