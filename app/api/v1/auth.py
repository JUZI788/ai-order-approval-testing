from fastapi import APIRouter, Depends

from app.core.auth import get_current_user
from app.core.config import get_settings
from app.core.exceptions import APIException
from app.core.responses import success_response
from app.core.security import create_access_token
from app.schemas import LoginRequest, LoginResponse, UserResponse
from app.services.users import get_user_with_password_by_username, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(payload: LoginRequest):
    user = get_user_with_password_by_username(payload.username)
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise APIException(401, "用户名或密码错误")

    settings = get_settings()
    token = create_access_token(user["id"], settings.token_expires_seconds)
    data = LoginResponse(
        access_token=token,
        expires_in=settings.token_expires_seconds,
        user={
            "id": user["id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
        },
    )
    return success_response(data.model_dump())


@router.get("/me")
def me(current_user: dict = Depends(get_current_user)):
    data = UserResponse(**current_user)
    return success_response(data.model_dump())
