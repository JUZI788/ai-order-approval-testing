from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


ERROR_MESSAGES = {
    400: (40001, "请求参数错误"),
    401: (40101, "未登录或 Token 无效"),
    403: (40301, "无权限访问"),
    404: (40401, "资源不存在"),
    409: (40901, "当前状态不允许该操作"),
    422: (42201, "业务规则校验失败"),
    500: (50001, "系统内部错误"),
}


class APIException(Exception):
    def __init__(self, status_code: int, message: str | None = None, errors: list[dict] | None = None):
        self.status_code = status_code
        self.code, default_message = ERROR_MESSAGES.get(status_code, (50001, "系统内部错误"))
        self.message = message or default_message
        self.errors = errors


def error_response(status_code: int, code: int, message: str, errors: list[dict] | None = None) -> JSONResponse:
    payload = {"code": code, "message": message, "data": None}
    if errors is not None:
        payload["errors"] = errors
    return JSONResponse(status_code=status_code, content=payload)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIException)
    async def api_exception_handler(_: Request, exc: APIException):
        return error_response(exc.status_code, exc.code, exc.message, exc.errors)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        code, default_message = ERROR_MESSAGES.get(exc.status_code, (50001, "系统内部错误"))
        message = exc.detail if isinstance(exc.detail, str) else default_message
        return error_response(exc.status_code, code, message)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError):
        errors = [
            {
                "field": ".".join(str(part) for part in error["loc"] if part != "body"),
                "reason": error["msg"],
            }
            for error in exc.errors()
        ]
        return error_response(400, 40001, "请求参数错误", errors)

    @app.exception_handler(Exception)
    async def unexpected_exception_handler(_: Request, __: Exception):
        return error_response(500, 50001, "系统内部错误")
