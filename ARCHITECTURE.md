# Krikbuzz Live — System Architecture

This document describes the runtime architecture, data flows, concurrency guarantees, real-time protocols, AI grounding design, security model, and horizontal scaling strategy for **Krikbuzz Live**.

---

## 1. High-Level Architecture

```mermaid
flowchart TB
    subgraph Clients["Clients (Browser and Mobile)"]
        SPA["React 18 + Vite + Tailwind SPA"]
        WSC["Native WebSocket Client (useMatchWebSocket)"]
    end

    subgraph Edge["Edge Reverse Proxy"]
        NGX["Nginx (/api REST and /ws Upgrade)"]
    end

    subgraph App["FastAPI Backend Cluster (Stateless Replicas)"]
        API["REST API Layer (auth, matches, predictions, leaderboard, chat, ask, simulate)"]
        SVC["Domain Services (match, prediction, chat)"]
        WSM["WebSocketManager (replay buffer and local fan-out)"]
        SIM["Simulator Engine and Scheduler (leader-elected loop)"]
        AI["Async AI Layer (commentary, ask, moderation, summary)"]
        MW["Middleware (CORS, security headers, rate limit)"]
    end

    subgraph Infra["State, Messaging and External AI"]
        PG[("PostgreSQL 16 - Durable Source of Truth")]
        RD[("Redis 7 - Pub/Sub and Leader Lock")]
        GM["Google Gemini API"]
    end

    SPA -->|"HTTPS JSON"| NGX
    WSC -->|"WSS /ws?matchId=demo&since=seq"| NGX
    NGX --> MW
    MW --> API
    MW --> WSM
    API --> SVC
    SVC --> PG
    API --> AI
    SIM -->|"Atomic seq + commit"| PG
    SIM -->|"Leader lock SET NX EX"| RD
    SIM -->|"Broadcast"| WSM
    WSM -->|"Replay seq > since"| PG
    WSM <-->|"Cross-instance fan-out"| RD
    AI -->|"Timeout + retry"| GM
    AI -->|"Async commentary_update"| WSM
```

---

## 2. Core Design Principles

1. **PostgreSQL is the single source of truth:** Redis Pub/Sub is strictly a transient fan-out bus; every delivery is committed to PostgreSQL *before* broadcast so reconnecting clients always replay durable history.
2. **Non-blocking real-time path:** Ball simulation persists → broadcasts immediately → dispatches Gemini commentary asynchronously (`asyncio.create_task`). AI latency or outages never stall live score delivery.
3. **Race-safe live/replay transition:** Clients connecting mid-stream never miss a delivery or receive out-of-order duplicates.
4. **Verified AI grounding:** *Ask the Match* executes SQL aggregations over persisted tables and passes only factual context to Gemini; unsupported queries return an explicit refusal.
5. **Graceful degradation:** Without `REDIS_URL` or `GEMINI_API_KEY`, the backend automatically falls back to in-process WebSocket fan-out, local simulator leadership, and deterministic commentary/moderation/Q&A.

---

## 3. Codebase Module Map

| Layer | Directory / Files | Responsibility |
| :--- | :--- | :--- |
| **Entry & Lifespan** | `backend/app/main.py` | App creation, middleware, routes, `/ws` endpoint, startup/shutdown lifecycle |
| **Configuration & Security** | `backend/app/core/{config,security,exceptions}.py` | Pydantic settings, Argon2id hashing (`pwdlib`), JWT (`PyJWT`), safe exception handlers |
| **Database** | `backend/app/database/{base,connection}.py`, `backend/alembic/` | Async SQLAlchemy 2.0 engine/sessions, PG + SQLite support, migrations (`0001_initial_schema`) |
| **ORM Models** | `backend/app/models/{user,match,innings,ball,prediction,chat_message}.py` | Normalized relational schema with FK cascades, unique & check constraints, indexes |
| **Schemas** | `backend/app/schemas/*.py` | Pydantic v2 request/response contracts |
| **API Routes** | `backend/app/api/routes/*.py`, `dependencies.py` | REST handlers + JWT/admin auth dependencies |
| **Services** | `backend/app/services/{match,prediction,chat}_service.py` | Scorecards, prediction locking/scoring, leaderboard SQL aggregation, moderated chat |
| **Simulator** | `backend/app/simulator/{scoring,engine,scheduler}.py` | Realistic cricket rules, atomic ball persistence, Redis leader-locked loop |
| **WebSockets** | `backend/app/websocket/{events,replay,manager}.py` | Event serialization, replay merge/dedupe, connection registry, Redis Pub/Sub bridge |
| **AI Services** | `backend/app/ai/{gemini_client,commentary,ask_match,moderation,innings_summary}.py` | Async Gemini wrapper (timeouts + retries) and deterministic fallbacks |
| **Middleware** | `backend/app/middleware/rate_limit.py` | Security headers, request timing, sliding-window rate limiter (`5 msgs / 10s`) |
| **Frontend** | `frontend/src/{pages,components,context,hooks,services,utils}/` | Responsive UI, Auth/Toast context, Axios JWT client, native WS hook with gap catch-up |

---

## 4. End-to-End Delivery Flow

```mermaid
sequenceDiagram
    participant SCH as SimulatorScheduler
    participant ENG as simulate_one_ball
    participant DB as PostgreSQL
    participant WSM as WebSocketManager
    participant RD as Redis Pub/Sub
    participant C as Connected Clients
    participant AI as Gemini Commentary Task

    SCH->>RD: Acquire/Renew leader lock (SET NX EX / Lua)
    RD-->>SCH: Lock held
    SCH->>ENG: Tick every 3.0s
    ENG->>DB: Lock match row (SELECT ... FOR UPDATE)
    ENG->>DB: Increment match.last_seq, insert Ball, update Innings & sim_state_json
    opt Over completed (legal_balls % 6 == 0)
        ENG->>DB: Score pending predictions for over
    end
    ENG->>DB: COMMIT transaction
    ENG->>WSM: Broadcast canonical ball event
    WSM->>C: Deliver locally via asyncio.gather
    WSM->>RD: Publish envelope (origin, matchId, event)
    RD-->>WSM: Sibling instances deliver to their local sockets
    opt If predictions scored
        ENG->>WSM: Broadcast leaderboard_update
    end
    opt If GEMINI_API_KEY configured
        ENG-->>AI: asyncio.create_task (non-blocking)
        AI->>DB: Update ball.commentary & status='ai'
        AI->>WSM: Broadcast commentary_update
    end
```

---

## 5. Race-Safe WebSocket Reconnection Algorithm

Endpoint: `ws(s)://<host>/ws?matchId=demo&since=<seq>`

### Server-side Guarantee (`app/websocket/manager.py` & `replay.py`)
1. Accept WebSocket connection.
2. Register `ClientConnection(replaying=True, highest_sent_seq=since, buffer=deque(maxlen=5000))` in `_connections[matchId]` **before** executing any DB query.
3. While `replaying=True`, `_deliver_local()` appends incoming live events into `client.buffer` instead of sending them immediately.
4. Query PostgreSQL for persisted `Ball` rows where `seq > cursor_seq ORDER BY seq ASC` in bounded chunks of 500 and send each ball, advancing `highest_sent_seq`.
5. Drain `client.buffer` through `merge_replay_and_buffer()`:
   - Discard any ball event with `seq <= highest_sent_seq`.
   - Sort remaining unique ball events strictly ascending by `seq`.
   - Preserve arrival order for non-ball events (`chat`, `commentary_update`, `leaderboard_update`, `match_state`).
6. When `client.buffer` is empty, set `client.replaying = False` synchronously inside the single-threaded asyncio event loop (no `await` between check and flip — zero race window).

```mermaid
stateDiagram-v2
    [*] --> Accepted: WS Connect (matchId, since)
    Accepted --> Replaying: Register replaying=True, empty buffer
    Replaying --> Replaying: Query DB chunk (seq > cursor) and send
    Replaying --> Draining: No more DB rows
    Draining --> Draining: Pop buffer, dedupe, sort ASC, send
    Draining --> Live: Buffer empty (atomic flip replaying=False)
    Live --> Live: Send live events where seq > highest_sent_seq
    Live --> [*]: Disconnect and cleanup
```

### Client-side Guarantee (`frontend/src/hooks/useMatchWebSocket.js`)
- Tracks `lastSeq` in a ref (never stale across closures).
- Ignores duplicates (`seq <= lastSeq`).
- Detects gaps (`seq > lastSeq + 1`) and calls `GET /api/matches/:id/balls?since=<lastSeq>` to backfill.
- Reconnects automatically with exponential backoff (`1s → 2s → 4s → 8s → 15s cap`).
- Sends heartbeat `ping` every 25s.

---

## 6. Database Architecture & Consistency

### Tables & Relationships
- **`users`**: `id`, `name`, `email (UQ)`, `password_hash`, `role (fan|admin)`, `avatar`, `created_at`
- **`matches`**: `id`, `match_identifier (UQ, incl. 'demo')`, `team_a`, `team_b`, `status`, `current_innings`, `total_overs`, `last_seq`, `sim_state_json`, `venue`, `result_text`, timestamps
- **`innings`**: `id`, `match_id (FK)`, `innings_number`, `batting_team`, `bowling_team`, `total_runs`, `wickets`, `legal_balls`, extras breakdown (`wides`, `no_balls`, `byes`, `leg_byes`), `fours`, `sixes`, `target`, `status`, `summary_json` — `UNIQUE (match_id, innings_number)`
- **`balls`**: `id`, `match_id (FK)`, `innings_id (FK)`, `innings_number`, `seq`, `over_number`, `ball_number`, `batter`, `bowler`, `batter_runs`, `extras`, `total_runs`, `innings_total_runs`, `innings_wickets`, `extra_type`, `is_legal`, `wicket`, `dismissal_type`, `dismissed_batter`, `commentary`, `ai_commentary_status`, `timestamp` — `UNIQUE (match_id, seq)`
- **`predictions`**: `id`, `user_id (FK)`, `match_id (FK)`, `innings`, `over_number`, `bucket (0-5|6-10|11+)`, `actual_runs`, `points`, `status`, timestamps — `UNIQUE (user_id, match_id, innings, over_number)`
- **`chat_messages`**: `id`, `user_id (FK)`, `match_id (FK)`, `text`, `moderation_status`, `moderation_reason`, `timestamp`

### Indexes & Atomic Sequence Allocation
- `ix_balls_match_seq` `(match_id, seq)` — powers O(log N) replay queries.
- `ix_balls_match_innings_over` `(match_id, innings_number, over_number)` — powers prediction locking and over scoring.
- `ix_predictions_match_innings_over` `(match_id, innings, over_number)` — powers instant over settlement.
- `ix_chat_match_timestamp` `(match_id, timestamp)` — powers chronological chat history.
- **Sequence allocation:** On PostgreSQL, `SELECT ... FROM matches WHERE match_identifier = :id FOR UPDATE` serializes sequence increments atomically across instances. On SQLite, a per-match `asyncio.Lock` guards the transaction.
- **Demo match cycling:** When innings 2 finishes on `demo`, innings counters reset for a fresh cycle while `match.last_seq` continues strictly monotonically upward so WebSocket replay never breaks.

---

## 7. Cricket Simulator & Distributed Leader Election

- **Rules (`scoring.py`):** Realistic T20 outcome weights (~135–175 runs / 20 overs), legal balls increment only on non-wide/non-no-ball deliveries, strike rotates on odd runs and over ends, bowler rotates every over without repeating consecutive overs.
- **Leader Election (`scheduler.py`):** Each backend replica generates a unique `owner_id`. Before every tick it runs Redis `SET krikbuzz:sim_lock:demo <owner_id> NX EX 15` (or renews via Lua compare-and-expire if already leader). Releasing on shutdown uses Lua compare-and-delete so a stale pod cannot delete another pod's lock.
- **Restart resilience:** Active batters, bowler, partnership, and cycle are persisted in `matches.sim_state_json`, allowing seamless resumption after restarts.

---

## 8. AI Architecture & Safety Guardrails

| Feature | Input Scope | Failure / Timeout Fallback |
| :--- | :--- | :--- |
| **Ball Commentary** | Single delivery fields only (no match history/emotions) | Deterministic factual line (e.g., `0.1 FOUR! R. Sharma sends M. Siraj to the boundary.`) |
| **Ask the Match** | SQL-aggregated verified PostgreSQL facts only | Deterministic DB-formatted answer; unsupported questions return exact refusal string |
| **Chat Moderation** | Incoming user message text | Regex pre-filter for hate speech, slurs, harassment, threats, explicit content; HTTP `422` on reject |
| **Innings Summary** | Verified innings totals, top scorer, best bowler, boundaries | Deterministic 3-highlight summary JSON |

All Gemini calls go through `GeminiClient.generate_text()` using `asyncio.to_thread` wrapped in `asyncio.wait_for(timeout=8.0s)` with bounded exponential-backoff retries. `GEMINI_API_KEY` exists solely in the backend environment.

---

## 9. Security Architecture

- **Authentication:** Stateless JWT (`HS256`) with configurable expiry (`JWT_EXPIRE_MINUTES`).
- **Password storage:** Argon2id via `pwdlib`.
- **Authorization:** Server-side role enforcement via `require_admin` dependency; public signups always receive `role="fan"` (client-supplied roles ignored).
- **Rate limiting:** Async sliding-window limiter (`5 messages / 10 seconds` per user per match) returning HTTP `429` with `Retry-After`.
- **Input & query safety:** Pydantic v2 validation, parameterized SQLAlchemy ORM queries, safe error envelopes without stack traces, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
- **Proxy WebSocket safety:** `frontend/nginx.conf` sets `Upgrade`, `Connection "upgrade"`, and extended `proxy_read_timeout` for `/ws`.

---

## 10. Multi-Instance Redis Pub/Sub & 100,000-Fan Scaling Blueprint

### Current Multi-Instance Flow
Each `WebSocketManager` tags outbound Redis Pub/Sub messages on `krikbuzz:match:<id>` with its `instance_id`. Local clients receive the event immediately; sibling instances receive it via `psubscribe("krikbuzz:match:*")`, skip messages matching their own `instance_id` (preventing double delivery), and fan out to their connected sockets.

### Scaling to 100,000 Concurrent Fans
- **WebSocket Gateway Tier:** 20–40 stateless FastAPI pods (~2,500–5,000 sockets/pod) behind a Layer-7 load balancer (ALB / Envoy / Nginx) with tuned `ulimit -n` and TCP keepalives.
- **Message Bus:** Redis 7 Cluster with sharded Pub/Sub (`SPUBLISH`/`SSUBSCRIBE`) per match shard to eliminate single-node fan-out bottlenecks.
- **Database Tier:** Primary PostgreSQL for writes + read replicas for match details, leaderboard, and replay queries; PgBouncer transaction pooling.
- **Thundering-Herd Protection:** Cache `GET /api/matches/demo` and recent replay slices (`seq > N`) in Redis for 1–2s; enforce client jittered exponential backoff on reconnect.
- **Broadcast Optimization:** Serialize each event JSON string once per pod before writing to sockets; bound per-client send queues and drop slow consumers (they recover seamlessly via `?since=<lastSeq>`).

---

## 11. Local vs Production Deployment Topology

| Concern | Local Dev (`backend/.env`) | Production (`docker-compose.yml`) |
| :--- | :--- | :--- |
| **Database** | `sqlite+aiosqlite:///./krikbuzz_dev.db` | PostgreSQL 16 (`postgresql+asyncpg://...`) |
| **Migrations** | `alembic upgrade head` | Runs automatically in container entrypoint |
| **Pub/Sub & Lock** | In-process local fallback | Redis 7 (`redis://redis:6379/0`) |
| **Reverse Proxy** | Vite dev server proxy (`/api`, `/ws`) | Nginx (`frontend/nginx.conf`) |
| **AI Provider** | Deterministic fallback (or Gemini key) | Google Gemini API (key injected via env) |

---

## 12. Verified Performance Baseline

Measured with `backend/load_test_ws.py` against a single local Uvicorn worker (SQLite, in-process broadcast, `SIMULATOR_INTERVAL_SECONDS=1.5`, 50 simultaneous WebSocket clients, 10 mid-stream disconnect/reconnect clients):

- **Frames delivered:** 550 / 550 (11 unique balls)
- **Event loss:** 0
- **Duplicate events:** 0
- **Sequence gaps:** 0
- **Reconnection recovery:** 10 / 10 (100%)
- **Transport errors:** 0
- **Latency:** min `4.30 ms`, avg `295.35 ms`, p95 `2128.10 ms`, max `2173.06 ms` *(p95/max includes initial connection replay burst frames and single-writer SQLite lock contention).*
