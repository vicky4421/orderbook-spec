from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field

class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8)
    name: str = Field(..., min_length=2)
    contact_number: str = Field(..., min_length=10)
    shop_name: str = Field(..., min_length=2)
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
