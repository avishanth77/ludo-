"""RFC 9457 Problem Details error classes and FastAPI handlers."""

from __future__ import annotations

from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ProblemError(Exception):
    def __init__(
        self,
        *,
        status: int,
        title: str,
        detail: str,
        error_type: str = "about:blank",
        code: str = "error",
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.title = title
        self.detail = detail
        self.error_type = error_type
        self.code = code


def _problem_response(
    *,
    request: Request,
    status: int,
    title: str,
    detail: str,
    error_type: str,
    errors: list[dict] | None = None,
) -> JSONResponse:
    req_id = getattr(request.state, "request_id", None) or str(uuid4())
    body: dict = {
        "type": error_type,
        "title": title,
        "status": status,
        "detail": detail,
        "instance": str(request.url.path),
        "request_id": req_id,
    }
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(status_code=status, content=body, media_type="application/problem+json")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ProblemError)
    async def handle_problem_error(request: Request, exc: ProblemError) -> JSONResponse:
        return _problem_response(
            request=request,
            status=exc.status,
            title=exc.title,
            detail=exc.detail,
            error_type=exc.error_type,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        formatted = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", ())),
                "code": err.get("type", "invalid"),
                "message": err.get("msg", "Invalid value"),
            }
            for err in exc.errors()
        ]
        return _problem_response(
            request=request,
            status=422,
            title="Validation Failed",
            detail="One or more request fields failed validation.",
            error_type="https://api.ludo.local/errors/validation-error",
            errors=formatted,
        )
