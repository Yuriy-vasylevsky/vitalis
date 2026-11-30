"""Local API foundation; no health data ingestion or external calls."""

from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.core.analytics_startup import open_configured_store
from app.api.read_routes import router
from app.api.errors import install_handlers
from app.api.local_docs import install_docs


@asynccontextmanager
async def lifespan(app):
    app.state.analytics_store=open_configured_store()
    try:
        yield
    finally:
        if app.state.analytics_store is not None:
            app.state.analytics_store.close()


app = FastAPI(title="VITALIS", version="0.1.0",lifespan=lifespan,docs_url=None,redoc_url=None)
app.include_router(router)
install_handlers(app)
install_docs(app)


@app.get("/health")
def health() -> dict[str, str]:
    """Report process readiness without exposing system or user details."""
    return {"status": "ok"}
