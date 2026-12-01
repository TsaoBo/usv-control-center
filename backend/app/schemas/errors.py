"""★ 共用契約。統一錯誤格式：{"error": {"code": ..., "message": ...}}（architecture.md 8.1）。"""

from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
