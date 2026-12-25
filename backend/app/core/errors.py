"""Domain errors. Services raise these; API and MCP layers translate them."""
from typing import Any


class DomainError(Exception):
    status_code = 400

    def __init__(self, code: str, message: str, *, status_code: int | None = None,
                 details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        if status_code is not None:
            self.status_code = status_code

    def to_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class AuthError(DomainError):
    status_code = 401


class NotFoundError(DomainError):
    status_code = 404


class GuardrailViolation(DomainError):
    """A backend safety rule blocked the action (diet, allergen, budget, closed...)."""
    status_code = 422


class ConflictError(DomainError):
    status_code = 409
