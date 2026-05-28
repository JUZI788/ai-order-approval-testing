from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import APIException
from app.core.security import decode_access_token
from app.models import UserRole
from app.services.users import get_user_by_id


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise APIException(401, "未登录或 Token 无效")

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise APIException(401, "未登录或 Token 无效")

    user = get_user_by_id(user_id)
    if user is None:
        raise APIException(401, "未登录或 Token 无效")
    return user


def require_roles(*roles: UserRole) -> Callable[[dict], dict]:
    def dependency(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in {role.value for role in roles}:
            raise APIException(403, "无权限访问")
        return current_user

    return dependency
