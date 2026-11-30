from datetime import UTC, datetime
from typing import Literal

from beanie import Document, Indexed
from pydantic import Field


class User(Document):
    username: Indexed(str, unique=True)
    email: Indexed(str, unique=True)
    hashed_password: str
    name: str
    contact_number: str
    shop_name: str
    role: Literal["shop_owner", "supplier"] = "shop_owner"
    refresh_token: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "users"
