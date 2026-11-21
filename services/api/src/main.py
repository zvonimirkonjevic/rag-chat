"""API entrypoint; `app` is served by uvicorn."""
from fastapi import FastAPI


def create_app() -> FastAPI:
    """Build the FastAPI app and register its routes.

    Returns:
        The configured application with all routes registered.
    """
    app = FastAPI(
        title="RAG Chat API",
        description="Backend for the RAG chat application.",
        version="0.1.0",
    )

    @app.get("/health", tags=["Health"])
    async def health_check():
        """Report that the API process is up and serving requests."""
        return {"status": "healthy"}

    return app


app = create_app()
