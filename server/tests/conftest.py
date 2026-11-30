import os

os.environ.setdefault("JWT_SECRET_KEY", "pytest-only-ephemeral-key")

import pytest_asyncio
from app.main import app
from app.models.user import User
from beanie import init_beanie
from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient


@pytest_asyncio.fixture(autouse=True)
async def initialize_db():
    client = AsyncMongoMockClient()
    db = client.test_db

    async def mock_list_collection_names(*args, **kwargs):
        return []

    db.list_collection_names = mock_list_collection_names
    await init_beanie(database=db, document_models=[User])
    yield
    await db.drop_collection("users")


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
