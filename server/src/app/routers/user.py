from fastapi import APIRouter, HTTPException, Request, status

from app.schemas.user import UserRegisterRequest, UserResponse
from app.services.user_service import register_user
from app.core.rate_limit import check_register_rate_limit

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.post(
    "/register", status_code=status.HTTP_201_CREATED, response_model=UserResponse
)
async def register(request: Request, payload: UserRegisterRequest) -> UserResponse:
    allowed, retry_after = check_register_rate_limit(request)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )
    return await register_user(payload)
