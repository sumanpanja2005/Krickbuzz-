import os
import sys
from pathlib import Path

# Set test environment BEFORE importing app modules
TEST_DB_PATH = Path(__file__).parent / "test_krikbuzz.db"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["SIMULATOR_ENABLED"] = "false"
os.environ["REDIS_URL"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["JWT_SECRET"] = "test-jwt-secret-key-for-krikbuzz-live-suite"
os.environ["ENVIRONMENT"] = "test"

BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.core.security import create_access_token, hash_password
from app.database.connection import AsyncSessionLocal, init_db
from app.main import app
from app.models.ball import Ball
from app.models.chat_message import ChatMessage
from app.models.innings import Innings
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User
from app.services.chat_service import chat_rate_limiter
from app.simulator.engine import ensure_demo_match


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_database():
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    await init_db()
    yield
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except OSError:
            pass


@pytest_asyncio.fixture(autouse=True)
async def clean_state():
    """Reset tables and rate limiter before each test."""
    await chat_rate_limiter.reset()
    async with AsyncSessionLocal() as session:
        await session.execute(delete(ChatMessage))
        await session.execute(delete(Prediction))
        await session.execute(delete(Ball))
        await session.execute(delete(Innings))
        await session.execute(delete(Match))
        await session.execute(delete(User))
        await session.commit()
        await ensure_demo_match(session)
    yield


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest_asyncio.fixture
async def fan_auth(client):
    resp = await client.post(
        "/api/auth/signup",
        json={"name": "Alice Fan", "email": "alice@example.com", "password": "password123"},
    )
    assert resp.status_code == 201
    data = resp.json()
    return {"token": data["token"], "user": data["user"], "headers": {"Authorization": f"Bearer {data['token']}"}}


@pytest_asyncio.fixture
async def admin_auth():
    async with AsyncSessionLocal() as session:
        admin = User(
            name="Admin Boss",
            email="admin@krikbuzz.local",
            password_hash=hash_password("adminpass123"),
            role="admin",
            avatar="AB",
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)
        token = create_access_token(subject=admin.id, role="admin", email=admin.email)
        return {"token": token, "user": admin, "headers": {"Authorization": f"Bearer {token}"}}
