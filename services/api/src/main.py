"""API entrypoint; `app` is served by uvicorn."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core.database.client import init_db
from routers.chat import router as chat_router
from routers.files import router as files_router
from utils.config import Config
from utils.exceptions import (
    AppException,
    DatabaseError,
    DocumentNotFoundError,
    EmptyDocumentError,
    FileTooLargeError,
    SessionDeletedError,
    TooManyFilesError,
    UnsupportedFileTypeError,
)

_STATUS_BY_EXCEPTION: dict[type[AppException], int] = {
    TooManyFilesError: 413,
    FileTooLargeError: 413,
    UnsupportedFileTypeError: 415,
    EmptyDocumentError: 422,
    SessionDeletedError: 409,
    DocumentNotFoundError: 404,
    DatabaseError: 503,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(Config.database_url)
    yield


def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
    """Return an application error as JSON with a status matching its type."""
    return JSONResponse(
        status_code=_STATUS_BY_EXCEPTION.get(type(exc), 500),
        content=exc.to_dict(),
    )


def create_app() -> FastAPI:
    """Build the FastAPI app and register its routes.

    Returns:
        The configured application with all routes registered.
    """
    app = FastAPI(
        title="RAG Chat API",
        description="Backend for the RAG chat application.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_exception_handler(AppException, handle_app_exception)
    app.include_router(files_router)
    app.include_router(chat_router)

    @app.get("/health", tags=["Health"])
    async def health_check():
        """Report that the API process is up and serving requests."""
        return {"status": "healthy"}

    return app


app = create_app()
