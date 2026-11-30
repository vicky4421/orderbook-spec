from fastapi import HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserRegisterRequest, UserResponse


async def register_user(payload: UserRegisterRequest) -> UserResponse:

    normalized_username = payload.username.strip().lower()
    normalized_email = payload.email.strip().lower()

    existing_user = await User.find_one(
        {"$or": [{"username": normalized_username}, {"email": normalized_email}]}
    )

    # Check existing email or username (case-insensitive)
    if existing_user is not None:
        detail = (
            "User with this username already exists."
            if existing_user.username == normalized_username
            else "User with this email already exists."
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        )

    user = User(
        username=normalized_username,
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        name=payload.name.strip(),
        contact_number=payload.contact_number.strip(),
        shop_name=payload.shop_name.strip(),
        role=payload.role,
        refresh_token=None,
    )

    try:
        await user.insert()
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this username or email already exists.",
        )

    return UserResponse(
        id=str(user.id),
        username=user.username,
        email=user.email,
        name=user.name,
        contact_number=user.contact_number,
        shop_name=user.shop_name,
        role=user.role,
        created_at=user.created_at,
    )
