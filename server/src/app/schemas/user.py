from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field

from app.core.sanitization import (
    ContactNumber,
    EmailText,
    HumanText,
    Password,
    Username,
)

class UserRegisterRequest(BaseModel):
    username: Username = Field(...)
    email: EmailText = Field(...)
    password: Password = Field(...)
    name: HumanText = Field(..., min_length=2)
    contact_number: ContactNumber = Field(...)
    shop_name: HumanText = Field(..., min_length=2)
    role: Literal["shop_owner", "supplier"] = "shop_owner"

class UserResponse(BaseModel):
    id: str
    username: str
    email: EmailStr
    name: str
    contact_number: str
    shop_name: str
    role: Literal["shop_owner", "supplier"]
    created_at: datetime

    model_config = {
        "from_attributes": True
    }
