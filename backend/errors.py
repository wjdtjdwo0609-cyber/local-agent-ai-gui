"""AppError 계층 — REST/WS 통합 에러 응답."""
from __future__ import annotations


class AppError(Exception):
    """애플리케이션 도메인 에러. FastAPI 핸들러와 WS 모두에서 일관 응답."""

    code: str = "app_error"
    http_status: int = 400

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        http_status: int | None = None,
        hints: list[dict] | None = None,
    ):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status
        self.hints = hints or []

    def to_dict(self) -> dict:
        out: dict = {"type": "error", "code": self.code, "message": self.message}
        if self.hints:
            out["hints"] = self.hints
        return out


class ValidationError(AppError):
    code = "validation"
    http_status = 400


class NotFoundError(AppError):
    code = "not_found"
    http_status = 404


class ConflictError(AppError):
    code = "conflict"
    http_status = 409


class BackendUnavailable(AppError):
    code = "backend_unavailable"
    http_status = 503


class ResourceExhausted(AppError):
    code = "resource_exhausted"
    http_status = 429
