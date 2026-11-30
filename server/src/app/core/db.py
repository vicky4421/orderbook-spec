from beanie import init_beanie
from pymongo import AsyncMongoClient

from app.core.config import settings
from app.models.user import User


async def init_db() -> None:
    client = AsyncMongoClient(settings.MONGODB_URI)
    await init_beanie(database=client[settings.DB_NAME], document_models=[User])
