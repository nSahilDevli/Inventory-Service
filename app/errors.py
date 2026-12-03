"""RFC 7807-style problem responses."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas import LineError, Problem

PROBLEM_BASE = "https://inventory.example.com/problems"


class DomainError(Exception):
    def __init__(
        self,
        *,
        status: int,
        type_suffix: str,
        title: str,
        detail: str,
        errors: list[LineError] | None = None,
    ) -> None:
        self.status = status
        self.type_suffix = type_suffix
        self.title = title
        self.detail = detail
        self.errors = errors
        super().__init__(detail)


def problem_response(problem: Problem) -> JSONResponse:
    return JSONResponse(
        status_code=problem.status,
        content=problem.model_dump(by_alias=True, exclude_none=True),
    )


def to_problem(exc: DomainError) -> Problem:
    return Problem(
        type=f"{PROBLEM_BASE}/{exc.type_suffix}",
        title=exc.title,
        status=exc.status,
        detail=exc.detail,
        errors=exc.errors,
    )


async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    return problem_response(to_problem(exc))


async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    problem = Problem(
        type=f"{PROBLEM_BASE}/validation-error",
        title="Validation error",
        status=422,
        detail="Request body or parameters failed schema validation",
        errors=[
            LineError(detail=f"{'.'.join(str(p) for p in err.get('loc', []))}: {err.get('msg')}")
            for err in exc.errors()
        ],
    )
    return problem_response(problem)