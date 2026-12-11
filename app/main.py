"""FastAPI application entry point for Secure Task API."""

from collections.abc import Awaitable, Callable
import logging
import time

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse

import app.models.task  # noqa: F401
from app.database import Base, engine
from app.routers import tasks

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Secure Task API")


@app.middleware("http")
async def log_request_latency(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Log HTTP request method, path, client IP, status code, and latency in ms."""
    start_time = time.perf_counter()
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_ms = (time.perf_counter() - start_time) * 1000
        client_ip = request.client.host if request.client else "unknown"
        logger.info(
            "%s %s from %s completed %d in %.2fms",
            request.method,
            request.url.path,
            client_ip,
            status_code,
            duration_ms,
        )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unhandled exceptions server-side and return a generic 500 error."""
    logger.error(
        "Unhandled error on %s %s: %s",
        request.method,
        request.url,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


@app.get("/", tags=["health"])
def health_check() -> dict[str, str]:
    """Return basic service health status."""
    return {"status": "ok"}


app.include_router(tasks.router)
