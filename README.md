# Krikbuzz Live

**Real-Time Cricket Match Centre with AI** — a full-stack, production-ready live cricket platform featuring sub-second native WebSocket broadcasting, race-safe PostgreSQL replay recovery, an always-live autonomous T20 simulator, over-run predictions, live leaderboards, AI-moderated fan chat, and database-grounded Google Gemini AI assistants.

---

## 1. Project Overview

Krikbuzz Live is engineered to solve real-world live sports broadcasting challenges:
- **Zero missed deliveries:** Strictly increasing per-match sequence numbers persisted in PostgreSQL before broadcasting.
- **Race-safe reconnection:** Clients reconnect to `/ws?matchId=demo&since=<seq>`; the server buffers incoming live events while streaming missed persisted balls, then atomically deduplicates and transitions to live delivery.
- **Non-blocking AI:** Live ball events are committed and broadcast immediately; Google Gemini commentary runs asynchronously as a follow-up event so AI latency never delays the scoreboard.
- **Grounded AI Q&A:** *Ask the Match* computes answers from SQL aggregations over verified database records and refuses unsupported questions.
- **Safe community chat:** Sliding-window rate limiting (`5 messages / 10 seconds` per user) combined with AI + deterministic moderation (HTTP `422` on rejection).

---

## 2. Features

| Module | Capabilities |
| :--- | :--- |
| **Live Match Centre** | Real-time score header, CRR/RRR, target, partnership, boundaries, extras, batting & bowling scorecards, Recharts runs-per-over visualization, ball-by-ball feed grouped by over |
| **Match Simulator** | Always-live `demo` match generating realistic deliveries every 3 seconds indefinitely (dots, 1–6, wickets, wides, no-balls, byes, leg-byes, strike rotation, bowler changes, innings transitions, automatic cycling with monotonic `seq`) |
| **WebSocket Infrastructure** | Native FastAPI + browser `WebSocket` API, race-safe replay buffer, sequence gap detection with REST catch-up, exponential backoff reconnect, Redis Pub/Sub multi-instance fan-out |
| **Predictions & Leaderboard** | Over bucket predictions (`0-5`, `6-10`, `11+`), locking when the target over begins, unique constraint preventing duplicates, exact (`10 pts`) & adjacent (`3 pts`) automatic scoring, live SQL-aggregated leaderboard |
| **Fan Zone Chat** | Real-time WebSocket chat, history persistence, user avatars, timestamps, `5 msgs / 10s` rate limiter (`429`), AI + deterministic moderation (`422`) |
| **Ask the Match AI** | Database-grounded Q&A (top scorer, best bowler, runs, wickets, run rate, previous over, extras, boundaries) with explicit refusal for unsupported questions |
| **Auth & Security** | JWT Bearer auth, Argon2id password hashing (`pwdlib`), `fan` and `admin` roles enforced server-side, CORS, security headers, centralized safe exception handling |
| **Admin Controls** | Protected `POST /api/matches/:id/simulate` endpoint and admin-only button in Profile |

---

## 3. Technology Stack

- **Frontend:** React 18, Vite 6, JavaScript ES6+, Tailwind CSS 3, React Router DOM 6, Axios, Context API, Native WebSocket API, Lucide React, Recharts
- **Backend:** Python 3.12+ (verified on 3.13), FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 (async), `asyncpg` (PostgreSQL), `aiosqlite` (local/test fallback), Alembic, PyJWT, `pwdlib[argon2]`, `redis-py` async, `google-genai`
- **Database & Infra:** PostgreSQL 16, Redis 7 Pub/Sub + distributed lock, Docker Compose, Nginx reverse proxy with WebSocket upgrade support
- **Testing & Load Testing:** Pytest, `pytest-asyncio`, HTTPX, Starlette WebSocket TestClient, Locust, custom `asyncio` 50-client WebSocket load tester

---

## 4. System Architecture

```mermaid
flowchart LR
    subgraph Clients["Browser / Mobile Clients"]
        UI["React + Vite + Tailwind UI"]
        WS_C["Native WebSocket Client\n(seq dedupe + backoff)"]
    end

    subgraph Edge["Reverse Proxy"]
        NGX["Nginx (/api + /ws upgrade)"]
    end

    subgraph Backend["FastAPI Cluster (N Instances)"]
        API["REST API Routes\n(Auth, Matches, Predictions, Chat, Ask)"]
        WSM["WebSocket Manager\n(Race-safe Replay Buffer)"]
        SIM["Cricket Simulator\n(Leader Lock via Redis SET NX EX)"]
        AI["Async AI Services\n(Gemini + Deterministic Fallback)"]
    end

    subgraph Data["State & Messaging"]
        PG[("PostgreSQL\n(Source of Truth)")]
        RD[("Redis Pub/Sub\n& Leader Lock")]
        GM["Google Gemini API"]
    end

    UI -->|HTTPS REST| NGX
    WS_C -->|WSS /ws?matchId=demo&since=seq| NGX
    NGX --> API
    NGX --> WSM
    API --> PG
    API --> AI
    SIM -->|Atomic seq + persist| PG
    SIM -->|Broadcast| WSM
    SIM -->|Leader lock| RD
    WSM <-->|Pub/Sub fan-out| RD
    WSM -->|Replay seq > since| PG
    AI -->|Async timeout + retry| GM
    AI -->|commentary_update| WSM
```

---

## 5. Folder Structure

```text
Krikbuzz Live/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── common/          # Navbar, Footer, ConnectionBadge, ErrorBoundary, ProtectedRoute
│   │   │   ├── scoreboard/      # MatchHeader, BattingScorecard, BowlingScorecard, RunsPerOverChart
│   │   │   ├── commentary/      # CommentaryFeed (over-grouped + AI badge)
│   │   │   ├── predictions/     # PredictionPanel
│   │   │   ├── leaderboard/     # LeaderboardTable
│   │   │   ├── chat/            # FanChatPanel
│   │   │   └── ai/              # AskMatchPanel
│   │   ├── context/             # AuthContext, ToastContext
│   │   ├── hooks/               # useMatchWebSocket
│   │   ├── layouts/             # MainLayout
│   │   ├── pages/               # Home, LiveMatch, Predictions, Leaderboard, FanZone, AskMatch, Auth, Profile
│   │   ├── services/            # api.js (Axios + WS URL builder)
│   │   ├── utils/               # format.js
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.js
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/          # health, auth, matches, predictions, leaderboard, chat, ask, simulation
│   │   │   └── dependencies.py
│   │   ├── core/                # config, security, exceptions
│   │   ├── database/            # base, connection
│   │   ├── models/              # user, match, innings, ball, prediction, chat_message
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   ├── services/            # match_service, prediction_service, chat_service
│   │   ├── websocket/           # events, replay, manager (Redis Pub/Sub + race-safe buffer)
│   │   ├── simulator/           # scoring, engine, scheduler
│   │   ├── ai/                  # gemini_client, commentary, ask_match, moderation, innings_summary
│   │   ├── middleware/          # rate_limit, security headers
│   │   └── main.py
│   ├── alembic/                 # migrations (0001_initial_schema.py)
│   ├── tests/                   # pytest suite (auth, simulator, predictions, chat, AI, WebSockets)
│   ├── Dockerfile
│   ├── load_test_ws.py          # 50-client simultaneous WS load test
│   ├── locustfile.py            # REST load test
│   ├── requirements.txt
│   └── .env.example
│
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## 6. Database ER Diagram

```mermaid
erDiagram
    USERS ||--o{ PREDICTIONS : submits
    USERS ||--o{ CHAT_MESSAGES : sends
    MATCHES ||--o{ INNINGS : has
    MATCHES ||--o{ BALLS : records
    MATCHES ||--o{ PREDICTIONS : receives
    MATCHES ||--o{ CHAT_MESSAGES : hosts
    INNINGS ||--o{ BALLS : contains

    USERS {
        string id PK
        string name
        string email UK
        string password_hash
        string role
        string avatar
        datetime created_at
    }
    MATCHES {
        string id PK
        string match_identifier UK
        string team_a
        string team_b
        string status
        int current_innings
        int total_overs
        int last_seq
        text sim_state_json
        datetime created_at
    }
    INNINGS {
        string id PK
        string match_id FK
        int innings_number
        string batting_team
        string bowling_team
        int total_runs
        int wickets
        int legal_balls
        int target
        string status
    }
    BALLS {
        string id PK
        string match_id FK
        string innings_id FK
        int innings_number
        int seq
        int over_number
        int ball_number
        string batter
        string bowler
        int batter_runs
        int extras
        int total_runs
        boolean is_legal
        boolean wicket
        text commentary
        datetime timestamp
    }
    PREDICTIONS {
        string id PK
        string user_id FK
        string match_id FK
        int innings
        int over_number
        string bucket
        int actual_runs
        int points
        string status
    }
    CHAT_MESSAGES {
        string id PK
        string user_id FK
        string match_id FK
        text text
        string moderation_status
        datetime timestamp
    }
```

Key constraints:
- `UNIQUE (match_id, seq)` on `balls` + `SELECT ... FOR UPDATE` on `matches` (PostgreSQL) / per-match async lock (SQLite) for atomic strictly increasing sequence allocation.
- `UNIQUE (user_id, match_id, innings, over_number)` on `predictions`.
- `CHECK (bucket IN ('0-5', '6-10', '11+'))` on `predictions`.
- `CHECK (role IN ('fan', 'admin'))` on `users`.
- Composite indexes: `ix_balls_match_seq`, `ix_balls_match_innings_over`, `ix_predictions_match_innings_over`, `ix_chat_match_timestamp`.

---

## 7. REST API Documentation

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | Health check (`{"status": "ok", ...}`) |
| `POST` | `/api/auth/signup` | Public | Register fan account (`201`) -> `{token, user}` |
| `POST` | `/api/auth/login` | Public | Login (`200`) -> `{token, user}` |
| `GET` | `/api/auth/me` | Bearer | Current authenticated user profile |
| `GET` | `/api/matches` | Public | List matches with innings summaries |
| `GET` | `/api/matches/:id` | Public | Full match detail, scorecards, partnership, recent overs & balls |
| `GET` | `/api/matches/:id/balls?since=<seq>` | Public | All balls with `seq > since`, ascending |
| `POST` | `/api/matches/:id/predictions` | Bearer | Submit over prediction (`0-5`, `6-10`, `11+`); `409` duplicate, `400` locked |
| `GET` | `/api/matches/:id/predictions/me` | Bearer | Authenticated user's predictions |
| `GET` | `/api/matches/:id/leaderboard` | Optional | SQL-aggregated ranked standings + `user_rank` |
| `GET` | `/api/matches/:id/chat` | Public | Chronological approved chat history |
| `POST` | `/api/matches/:id/chat` | Bearer | Moderated chat (`422` blocked, `429` >5 msgs / 10s) |
| `POST` | `/api/matches/:id/ask` | Public | Grounded match Q&A (`{"answer": "..."}`) |
| `POST` | `/api/matches/:id/simulate` | Admin | Manually advance match by 1 delivery (`403` for fans) |

---

## 8. WebSocket Protocol & Race-Safe Replay Algorithm

**Endpoint:** `ws(s)://<host>/ws?matchId=demo&since=<seq>`

### Canonical Ball Event
```json
{
  "type": "ball",
  "seq": 1,
  "matchId": "demo",
  "innings": 1,
  "over": 0,
  "ball": 1,
  "runs": 4,
  "totalRuns": 4,
  "wickets": 0,
  "isLegal": true,
  "wicket": false,
  "commentary": "0.1 FOUR! R. Sharma sends M. Siraj to the boundary."
}
```
Additional event types: `commentary_update`, `chat`, `leaderboard_update`, `match_state`, `pong`.

### Race-Safe Reconnection Sequence

```mermaid
sequenceDiagram
    participant C as Client (lastSeq=5)
    participant S as WebSocketManager
    participant DB as PostgreSQL

    C->>S: Connect /ws?matchId=demo&since=5
    S->>S: Accept & register client (replaying=True, buffer=[])
    S->>DB: SELECT * FROM balls WHERE seq > 5 ORDER BY seq ASC
    Note over S: Live ball #8 arrives mid-query -> appended to buffer (NOT sent yet!)
    DB-->>S: Returns balls [#6, #7]
    S->>C: Send replay #6, #7 (highest_sent_seq=7)
    S->>S: Pop buffer [#8], deduplicate seq <= 7, sort ASC
    S->>C: Send #8 (highest_sent_seq=8)
    S->>S: buffer empty -> synchronously flip replaying=False
    Note over C,S: Normal live delivery resumes (zero gap, zero duplicate!)
```

---

## 9. Cricket & Prediction Scoring Logic

### Cricket Rules
- Legal deliveries increment `legal_balls` (dots, runs off bat, wickets, byes, leg-byes).
- Wides and no-balls set `is_legal=False` and do **not** advance the over count.
- Strike swaps on odd batter runs / odd byes / odd leg-byes, and at the end of every completed over.
- Bowler rotates automatically at over end (never bowling consecutive overs).
- On innings completion (10 wickets, 20 overs, or target chased), an innings summary is generated and the match transitions to innings 2 (or loops continuously on `demo` while keeping `last_seq` strictly increasing).

### Prediction Scoring
Bucket order: `0-5` → `6-10` → `11+`
- Exact bucket match: **10 points**
- Adjacent bucket (distance 1): **3 points**
- Otherwise (distance 2): **0 points**

Predictions lock automatically as soon as the first ball (legal or illegal) of the target over is recorded.

---

## 10. AI Architecture (Google Gemini)

- **Backend-only API keys** via `GEMINI_API_KEY`.
- **Ball-by-ball commentary:** Ball persists → immediately broadcasts with deterministic factual fallback → async `asyncio.create_task` requests Gemini commentary → updates DB and emits `commentary_update`.
- **Ask the Match:** Intent classification → SQL aggregation in PostgreSQL → verified factual context sent to Gemini → concise answer. Out-of-scope or unavailable data returns:
  `"I don't have enough verified match data to answer that question."`
- **Chat Moderation:** Deterministic regex pre-check + Gemini JSON classifier; fails safely without crashing. Blocks hate speech, harassment, threats, abusive language, and explicit content with HTTP `422`.

---

## 11. Local Installation & Execution

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 16+ (or Docker)
- Redis 7+ (optional for single-instance local dev; required for multi-instance scaling)

### Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your DATABASE_URL, JWT_SECRET, REDIS_URL, and optional GEMINI_API_KEY

alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api` and `/ws` directly to `http://127.0.0.1:8000`.

### Docker Compose (Recommended Full Stack)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Docs: `http://localhost:8000/docs`
- WebSocket: `ws://localhost:3000/ws?matchId=demo&since=0`

---

## 12. Automated Tests & Load Test Results

### Pytest Suite
```bash
cd backend
pytest -v
```
Verified output: **9 passed, 1 warning in 1.38s** covering:
- Auth signup, login, duplicate email (`409`), wrong password (`401`), `/me`, admin RBAC (`403`/`200`)
- Cricket scoring, legal balls, wides, no-balls, wickets, over completion, `balls?since=` ordering
- Prediction locking, duplicate prevention (`409`), exact/adjacent scoring, leaderboard SQL ranking
- Chat moderation (`422`), rate limit (`429` on 6th message in 10s), history
- Ask the Match grounded SQL responses, unsupported question refusal, commentary fallback
- Race-safe replay buffer merging/deduplication and live FastAPI WebSocket replay + ping/pong

### Alembic Migration Check
```bash
cd backend
alembic upgrade head
```
Verified clean upgrade to `0001_initial_schema`.

### 50-Client Simultaneous WebSocket Load Test
```bash
cd backend
python load_test_ws.py --url ws://127.0.0.1:8013 --match-id demo --clients 50 --duration 12 --start-since 0
```
**Actual measured results** (50 concurrent clients, 10 mid-stream disconnects + reconnect replay, `SIMULATOR_INTERVAL_SECONDS=1.5`, single local Uvicorn worker with SQLite):

| Metric | Measured Value |
| :--- | :--- |
| Simultaneous Clients | **50** |
| Unique Balls Observed | **11** |
| Total Frames Delivered | **550 / 550** |
| Event Loss | **0** |
| Duplicate Events | **0** |
| Sequence Gaps | **0** |
| Mid-Stream Reconnection Recovery | **10 / 10 (100%)** |
| Transport Errors | **0** |
| Min Live Latency | **4.30 ms** |
| Average Latency | **295.35 ms** |
| P95 / Max Latency | **2128.10 ms / 2173.06 ms** *(includes initial replay frames caught during connection burst & SQLite single-writer lock)* |

### Locust REST Load Test
```bash
cd backend
locust -f locustfile.py --host=http://127.0.0.1:8000
```

---

## 13. Scaling Architecture for 100,000 Concurrent Fans

1. **Horizontal WebSocket Tier:** Deploy 20–40 stateless FastAPI pods (~2,500–5,000 concurrent sockets/pod depending on memory & `ulimit -n`). Terminate TLS at a load balancer (ALB/Nginx/Envoy) with WebSocket upgrade timeouts ≥ 300s.
2. **Redis Pub/Sub Fan-Out:** Every delivery is published once to `krikbuzz:match:<id>`. Use Redis Cluster or sharded pub/sub (Redis 7+) for high message throughput. PostgreSQL remains the **sole durable source of truth** for replay.
3. **Single-Writer Simulator Leader Election:** Only the pod holding the Redis distributed lock (`krikbuzz:sim_lock:demo`, `SET NX EX` + Lua renewal) simulates deliveries.
4. **Database Protection:**
   - Read replicas absorb `GET /api/matches/:id`, `GET /api/matches/:id/leaderboard`, and replay reads.
   - PgBouncer transaction pooling protects PostgreSQL connection limits.
   - Redis cache hot `GET /api/matches/demo` and recent replay slices (`seq > N`) with short TTLs (1–2s) to prevent thundering herds during mass reconnects.
5. **Backpressure & Fanout Efficiency:** Serialize each ball event JSON **once** before sending to all local sockets, enforce bounded per-client send queues, and disconnect slow consumers so they cleanly reconnect with `?since=<lastSeq>`.
6. **Observability:** Export Prometheus metrics for active sockets, broadcast latency histogram, replay queue depth, DB pool utilization, and Redis pub/sub lag.

---

## 14. Deployment Checklist

- Set strong `JWT_SECRET`, production `DATABASE_URL` (`postgresql+asyncpg://...`), `REDIS_URL`, and `FRONTEND_URL`.
- Run `alembic upgrade head` in your release step before starting API replicas.
- Ensure your reverse proxy forwards `Upgrade` and `Connection "upgrade"` headers on `/ws` (see `frontend/nginx.conf`).
- Keep `GEMINI_API_KEY` server-side only (never expose in Vite `VITE_*` variables).
