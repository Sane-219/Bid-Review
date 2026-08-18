"""统一业务错误与 HTTP 错误模型（contracts/rest-api.md）。"""


class APIError(Exception):
    def __init__(self, status: int, code: str, message: str, hint: str | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.hint = hint


class NotFoundError(APIError):
    def __init__(self, message: str = "resource not found"):
        super().__init__(404, "NOT_FOUND", message)


class ConflictError(APIError):
    def __init__(self, message: str, hint: str | None = None):
        super().__init__(409, "CONFLICT", message, hint)


class BusinessRuleError(APIError):
    def __init__(self, message: str, hint: str | None = None):
        super().__init__(422, "BUSINESS_RULE", message, hint)


class DegradedError(APIError):
    """网关不可用触发的降级语义（HTTP 503）。"""

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(503, "DEGRADED", message, hint)
