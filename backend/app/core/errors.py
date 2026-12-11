"""Structured domain exception hierarchy for HTTP error serialization."""


class DomainError(Exception):
    """Base error raised by CRUD/service layers and mapped to JSON responses."""

    def __init__(
        self,
        status_code: int,
        code: str,
        detail: str,
        *,
        retryable: bool = False,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail
        self.retryable = retryable


class NotFoundError(DomainError):
    """Raised when a requested resource does not exist or is out of scope."""

    def __init__(self, entity: str = "Resource", detail: str | None = None) -> None:
        super().__init__(
            status_code=404,
            code="NOT_FOUND",
            detail=detail or f"{entity} not found",
            retryable=False,
        )


class ConflictError(DomainError):
    """Raised on uniqueness, capacity, or lifecycle state conflicts."""

    def __init__(
        self,
        code: str = "CONFLICT",
        detail: str = "Conflict with current resource state",
        *,
        retryable: bool = False,
    ) -> None:
        super().__init__(
            status_code=409,
            code=code,
            detail=detail,
            retryable=retryable,
        )


class StaleVersionError(ConflictError):
    """Raised when a command's expected_version does not match the persisted row_version."""

    def __init__(self, detail: str = "Row version mismatch; refetch and retry") -> None:
        super().__init__(
            code="STALE_VERSION",
            detail=detail,
            retryable=False,
        )


class BusinessRuleError(DomainError):
    """Raised when request fields violate business validation rules."""

    def __init__(self, code: str = "INVALID_BUSINESS_RULE", detail: str = "Business rule violation") -> None:
        super().__init__(
            status_code=422,
            code=code,
            detail=detail,
            retryable=False,
        )


class BadRequestError(DomainError):
    """Raised when an HTTP request header or parameter is syntactically invalid."""

    def __init__(self, code: str = "BAD_REQUEST", detail: str = "Malformed request") -> None:
        super().__init__(
            status_code=400,
            code=code,
            detail=detail,
            retryable=False,
        )


class InvalidCursorError(DomainError):
    """Raised when a pagination cursor is malformed."""

    def __init__(self, detail: str = "Invalid pagination cursor") -> None:
        super().__init__(
            status_code=400,
            code="INVALID_CURSOR",
            detail=detail,
            retryable=False,
        )


class UnauthorizedError(DomainError):
    """Raised when authentication credentials are missing, invalid, expired, or revoked."""

    def __init__(
        self,
        code: str = "UNAUTHORIZED",
        detail: str = "Authentication credentials were not provided or are invalid",
    ) -> None:
        super().__init__(
            status_code=401,
            code=code,
            detail=detail,
            retryable=False,
        )


class ForbiddenError(DomainError):
    """Raised when an authenticated actor lacks permission for the requested operation."""

    def __init__(
        self,
        code: str = "FORBIDDEN",
        detail: str = "You do not have permission to perform this action",
    ) -> None:
        super().__init__(
            status_code=403,
            code=code,
            detail=detail,
            retryable=False,
        )
