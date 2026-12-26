import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import or_, select

from app.api.routes import (
    ask,
    auth,
    chat,
    health,
    leaderboard,
    matches,
    predictions,
    simulation,
)
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.database.connection import AsyncSessionLocal, dispose_engine, init_db
from app.middleware.rate_limit import SecurityHeadersMiddleware
from app.models.match import Match
from app.simulator.engine import ensure_demo_match
from app.simulator.scheduler import simulator_scheduler
from app.websocket.manager import ws_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("krikbuzz.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s (%s)", settings.APP_NAME, settings.ENVIRONMENT)
    # Create tables automatically on SQLite or dev bootstrap if not migrated yet
    if settings.is_sqlite:
        await init_db()
    else:
        try:
            await init_db()
        except Exception as exc:
            logger.warning("Database auto-init skipped (run alembic upgrade head): %s", exc)

    # Ensure the always-live demo match record exists
    try:
        async with AsyncSessionLocal() as session:
            await ensure_demo_match(session)
    except Exception as exc:
        logger.warning("Could not seed demo match during startup: %s", exc)

    await ws_manager.start()
    await simulator_scheduler.start()
    try:
        yield
    finally:
        logger.info("Shutting down %s...", settings.APP_NAME)
        await simulator_scheduler.stop()
        await ws_manager.stop()
        await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Real-Time Cricket Match Centre with AI commentary, predictions, live chat, and race-safe WebSockets.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)

    register_exception_handlers(app)

    @app.get("/")
    async def root():
        return {
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "ok",
            "docs": "/docs",
            "health": "/api/health",
            "demo_match": "/api/matches/demo",
            "websocket": "/ws?matchId=demo&since=0",
        }

    # Register REST API routes
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(matches.router)
    app.include_router(predictions.router)
    app.include_router(leaderboard.router)
    app.include_router(chat.router)
    app.include_router(ask.router)
    app.include_router(simulation.router)

    @app.websocket("/ws")
    async def match_websocket(
        websocket: WebSocket,
        matchId: str = Query(default="demo", min_length=1, max_length=100),
        since: int = Query(default=0, ge=0),
    ):
        """
        Native FastAPI WebSocket endpoint with race-safe replay from PostgreSQL.
        Query params:
          - matchId: match identifier (e.g. 'demo') or UUID
          - since: last successfully processed sequence number (default 0)
        """
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Match).where(
                    or_(Match.match_identifier == matchId, Match.id == matchId)
                )
            )
            match = result.scalar_one_or_none()
            if match is None:
                await websocket.close(code=4004, reason="Match not found")
                return

            client = await ws_manager.connect_with_replay(
                websocket=websocket,
                session=session,
                match_db_id=match.id,
                match_identifier=match.match_identifier,
                since_seq=since,
            )

        try:
            while True:
                data = await websocket.receive_text()
                # Lightweight client heartbeat handling
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.debug("WebSocket error for client=%s: %s", client.client_id, exc)
        finally:
            ws_manager.disconnect(client)

    return app


app = create_app()
