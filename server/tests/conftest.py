import pytest
from app.main import app
from app.models.user import User
from beanie import init_beanie
from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient


@pytest.asfixture(autouse=True)
async def initialize_db():
    client = AsyncMongoMockClient()  # error: Undefined name `AsyncMongomockClient`
    db = client.test_db
    await init_beanie(database=db, document_models=[User])
    yield
    await db.drop_collection("users")


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
