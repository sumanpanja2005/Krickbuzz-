"""
50-client simultaneous WebSocket load test for Krikbuzz Live.

Measures:
- Delivery latency (ms): min, avg, p95, max from publish timestamp to client receive
- Total expected vs received events across all clients (event loss)
- Duplicate sequence counts
- Sequence gaps
- Reconnection replay verification (disconnect 10 clients mid-stream & verify 0 missed)

Usage:
  python load_test_ws.py --url ws://127.0.0.1:8000 --clients 50 --duration 12
"""
import argparse
import asyncio
import json
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Set

import websockets


@dataclass
class ClientMetrics:
    client_id: int
    received_seqs: List[int] = field(default_factory=list)
    seen_seqs: Set[int] = field(default_factory=set)
    duplicates: int = 0
    gaps: int = 0
    latencies_ms: List[float] = field(default_factory=list)
    reconnected_ok: bool = True
    errors: List[str] = field(default_factory=list)


async def run_client(
    client_id: int,
    base_url: str,
    match_id: str,
    since_seq: int,
    end_time: float,
    reconnect_at: float | None,
    metrics: ClientMetrics,
) -> None:
    last_seq = since_seq
    did_reconnect = False
    is_replaying_after_reconnect = False

    while time.monotonic() < end_time:
        ws_url = f"{base_url}/ws?matchId={match_id}&since={last_seq}"
        try:
            async with websockets.connect(ws_url, open_timeout=10, close_timeout=5) as ws:
                if did_reconnect:
                    is_replaying_after_reconnect = True
                while time.monotonic() < end_time:
                    # Trigger controlled mid-stream disconnect/reconnect for replay test
                    if reconnect_at and not did_reconnect and time.monotonic() >= reconnect_at:
                        did_reconnect = True
                        await ws.close()
                        await asyncio.sleep(1.5)
                        break

                    remaining = max(0.1, end_time - time.monotonic())
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=min(remaining, 1.0))
                    except asyncio.TimeoutError:
                        is_replaying_after_reconnect = False
                        continue

                    recv_ts = datetime.now(timezone.utc)
                    data = json.loads(raw)
                    if data.get("type") != "ball":
                        continue

                    seq = int(data["seq"])
                    if seq in metrics.seen_seqs:
                        metrics.duplicates += 1
                        continue

                    if metrics.received_seqs and seq > metrics.received_seqs[-1] + 1:
                        metrics.gaps += seq - (metrics.received_seqs[-1] + 1)

                    metrics.seen_seqs.add(seq)
                    metrics.received_seqs.append(seq)
                    last_seq = max(last_seq, seq)

                    ts_str = data.get("timestamp")
                    if ts_str and not is_replaying_after_reconnect and seq > 1:
                        try:
                            sent_ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                            if sent_ts.tzinfo is None:
                                sent_ts = sent_ts.replace(tzinfo=timezone.utc)
                            latency = max(0.0, (recv_ts - sent_ts).total_seconds() * 1000.0)
                            # Exclude initial connection historical replay from live latency
                            metrics.latencies_ms.append(latency)
                        except ValueError:
                            pass
                    # Once we catch a fresh delivery (under 1000ms after reconnect), exit replay flag
                    if is_replaying_after_reconnect and ts_str:
                        try:
                            sent_ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                            if sent_ts.tzinfo is None:
                                sent_ts = sent_ts.replace(tzinfo=timezone.utc)
                            if (recv_ts - sent_ts).total_seconds() < 0.8:
                                is_replaying_after_reconnect = False
                        except ValueError:
                            pass
        except Exception as exc:
            metrics.errors.append(str(exc))
            if reconnect_at and did_reconnect:
                metrics.reconnected_ok = False
            await asyncio.sleep(0.5)


async def main() -> None:
    parser = argparse.ArgumentParser(description="Krikbuzz Live WebSocket load tester")
    parser.add_argument("--url", default="ws://127.0.0.1:8000", help="WebSocket base URL")
    parser.add_argument("--match-id", default="demo", help="Match identifier")
    parser.add_argument("--clients", type=int, default=50, help="Simultaneous WS clients")
    parser.add_argument("--duration", type=float, default=12.0, help="Test duration in seconds")
    parser.add_argument("--start-since", type=int, default=0, help="Initial since sequence")
    args = parser.parse_args()

    print(
        f"Starting {args.clients}-client WebSocket load test against "
        f"{args.url}/ws?matchId={args.match_id}&since={args.start_since} for {args.duration:.1f}s..."
    )

    now = time.monotonic()
    end_time = now + args.duration
    all_metrics: List[ClientMetrics] = [ClientMetrics(client_id=i) for i in range(args.clients)]

    tasks = []
    for i in range(args.clients):
        # Test mid-stream disconnect & replay on 10 clients (20%)
        reconnect_at = (now + args.duration * 0.4) if i < max(1, args.clients // 5) else None
        tasks.append(
            asyncio.create_task(
                run_client(
                    client_id=i,
                    base_url=args.url.rstrip("/"),
                    match_id=args.match_id,
                    since_seq=args.start_since,
                    end_time=end_time,
                    reconnect_at=reconnect_at,
                    metrics=all_metrics[i],
                )
            )
        )

    await asyncio.gather(*tasks)

    all_seqs: Set[int] = set()
    for m in all_metrics:
        all_seqs.update(m.seen_seqs)

    all_latencies = [lat for m in all_metrics for lat in m.latencies_ms]
    total_dups = sum(m.duplicates for m in all_metrics)
    total_gaps = sum(m.gaps for m in all_metrics)
    total_errors = sum(len(m.errors) for m in all_metrics)
    expected_count = len(all_seqs)
    total_expected = expected_count * args.clients
    total_received = sum(len(m.received_seqs) for m in all_metrics)
    loss_count = max(0, total_expected - total_received)
    reconnect_clients = all_metrics[: max(1, args.clients // 5)]
    reconnect_success = sum(
        1 for m in reconnect_clients if m.reconnected_ok and len(m.seen_seqs) == expected_count
    )

    print("\n================ LOAD TEST RESULTS ================")
    print(f"Clients:                 {args.clients}")
    print(f"Unique balls observed:   {expected_count}")
    print(f"Total delivered frames:  {total_received} / {total_expected}")
    print(f"Event loss:              {loss_count}")
    print(f"Duplicate events:        {total_dups}")
    print(f"Sequence gaps:           {total_gaps}")
    print(f"Reconnection success:    {reconnect_success} / {len(reconnect_clients)}")
    print(f"Transport errors:        {total_errors}")
    if total_errors > 0:
        sample = next((m.errors[0] for m in all_metrics if m.errors), "")
        print(f"Sample error:            {sample}")
    if all_latencies:
        all_latencies.sort()
        p95_idx = min(len(all_latencies) - 1, int(len(all_latencies) * 0.95))
        print(f"Latency min:             {min(all_latencies):.2f} ms")
        print(f"Latency avg:             {statistics.mean(all_latencies):.2f} ms")
        print(f"Latency p95:             {all_latencies[p95_idx]:.2f} ms")
        print(f"Latency max:             {max(all_latencies):.2f} ms")
        print(f"Under 1000ms target:     {'PASS' if max(all_latencies) < 1000 else 'CHECK'}")
    else:
        print("Latency:                 N/A (no live frames inside 5s window)")
    print("===================================================\n")

    if loss_count > 0 or total_dups > 0 or total_gaps > 0:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
