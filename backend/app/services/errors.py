"""商業規則的錯誤。由 api 層轉成 {"error": {"code", "message"}}。"""


class AppError(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code


class BadRequestError(AppError):
    status_code = 400
    code = "VALIDATION_ERROR"


class UnauthorizedError(AppError):
    status_code = 401
    code = "UNAUTHORIZED"


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class InvalidStateError(AppError):
    status_code = 409
    code = "INVALID_STATE"


class VesselTimeoutError(AppError):
    status_code = 504
    code = "VESSEL_TIMEOUT"
