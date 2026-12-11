"""FastAPI application entry point for the GAITH backend."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import app.models  # noqa: F401 - register all ORM models on SQLAlchemy metadata
from app.core.config import settings
from app.core.errors import DomainError
from app.routes.api import api_router

app = FastAPI(title=settings.APP_NAME, debug=settings.DEBUG)


@app.exception_handler(DomainError)
def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
    """Serialize DomainError into the architecture's structured JSON error format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "retryable": exc.retryable,
            "detail": exc.detail,
        },
    )


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
