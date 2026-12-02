"""把所有錯誤轉成 {"error": {"code", "message"}}（architecture.md 8.1）。"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.errors import ErrorBody, ErrorResponse
from app.services.errors import AppError

_HTTP_CODES = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}


def _response(status_code: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message))
    headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
    return JSONResponse(body.model_dump(), status_code=status_code, headers=headers)


async def _app_error(_: Request, exc: AppError) -> JSONResponse:
    return _response(exc.status_code, exc.code, exc.message)


async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = "；".join(
        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()
    )
    return _response(400, "VALIDATION_ERROR", f"參數錯誤（{details}）")


async def _http_error(_: Request, exc: HTTPException) -> JSONResponse:
    return _response(exc.status_code, _HTTP_CODES.get(exc.status_code, "HTTP_ERROR"), exc.detail)


async def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    return _response(500, "INTERNAL_ERROR", "伺服器發生錯誤")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)
