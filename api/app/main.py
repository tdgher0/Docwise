"""Create the Docwise API application and register its route groups."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .middleware import configure_middleware
from .observability import configure_logging
from .routers import documents, health, questions, workspaces
from .services.documents import seed_demo_document
from .services.workspaces import clear_orphaned_workspace_data, expire_idle_workspaces
from .settings import settings

configure_logging()


@asynccontextmanager
async def lifespan(_app):
    if settings.demo_read_only:
        seed_demo_document()
    if settings.temporary_workspaces_enabled:
        clear_orphaned_workspace_data()
        cleanup_task = asyncio.create_task(expire_idle_workspaces())
    else:
        cleanup_task = None

    try:
        yield
    finally:
        if cleanup_task:
            cleanup_task.cancel()
            try:
                await cleanup_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="Docwise API",
    version="0.1.0",
    description="Document ingestion and grounded question answering.",
    lifespan=lifespan,
)

configure_middleware(app)
app.include_router(health.router)
app.include_router(workspaces.router)
app.include_router(documents.router)
app.include_router(questions.router)
