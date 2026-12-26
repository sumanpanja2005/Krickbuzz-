import pytest
from starlette.testclient import TestClient

from app.database.connection import AsyncSessionLocal
from app.main import app
from app.simulator.engine import simulate_one_ball
from app.simulator.scoring import DeliveryOutcome
from app.websocket.replay import merge_replay_and_buffer


def test_merge_replay_and_buffer_race_safety():
    """Ensure duplicate/out-of-order buffered events are strictly ordered and deduplicated."""
    buffered = [
        {"type": "ball", "seq": 5, "runs": 1},
        {"type": "ball", "seq": 3, "runs": 4},  # already replayed -> discard
        {"type": "chat", "message": {"text": "Nice!"}},
        {"type": "ball", "seq": 4, "runs": 0},  # arrives out of order
        {"type": "ball", "seq": 5, "runs": 1},  # duplicate
        {"type": "ball", "seq": 6, "runs": 6},
    ]
    ordered, new_high = merge_replay_and_buffer(highest_sent_seq=3, buffered_events=buffered)
    ball_seqs = [e["seq"] for e in ordered if e["type"] == "ball"]
    assert ball_seqs == [4, 5, 6]
    assert new_high == 6
    assert any(e["type"] == "chat" for e in ordered)


@pytest.mark.asyncio
async def test_websocket_replay_and_live_delivery():
    # Pre-seed 3 balls in DB
    async with AsyncSessionLocal() as session:
        for r in (1, 4, 6):
            await simulate_one_ball(
                session, "demo",
                forced_outcome=DeliveryOutcome(r, 0, r, None, True, False, None),
                broadcast=False,
            )

    # Connect with since=1 using Starlette TestClient WebSocket
    with TestClient(app) as tc:
        with tc.websocket_connect("/ws?matchId=demo&since=1") as ws:
            msg2 = ws.receive_json()
            msg3 = ws.receive_json()
            assert msg2["type"] == "ball" and msg2["seq"] == 2 and msg2["runs"] == 4
            assert msg3["type"] == "ball" and msg3["seq"] == 3 and msg3["runs"] == 6

            # Heartbeat ping/pong
            ws.send_text("ping")
            pong = ws.receive_json()
            assert pong["type"] == "pong"
