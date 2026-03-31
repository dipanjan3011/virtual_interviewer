"""
FastAPI application for the Virtual Interviewer.

This is the main entry point for the API server.
It initializes the database on startup and mounts all route handlers.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.routes import router
from db.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup, clean up on shutdown."""
    init_db()
    print("Database initialized.")
    yield
    print("Shutting down.")


app = FastAPI(
    title="Virtual Interviewer API",
    description=(
        "AI-powered interview simulator that generates role-specific questions, "
        "evaluates candidate answers in real-time using OpenAI and Gemini, "
        "and provides detailed guidance for improvement."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(router)
