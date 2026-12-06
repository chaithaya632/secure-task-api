"""FastAPI application entry point for Secure Task API."""

import logging

from fastapi import FastAPI, Request, status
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
