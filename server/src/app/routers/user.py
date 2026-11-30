from fastapi import APIRouter, status

from app.schemas.user import UserRegisterRequest, UserResponse
from app.services.user_service import register_user

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.post(
    "/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse
)
async def register(payload: UserRegisterRequest) -> UserResponse:
    return await register_user(payload)
