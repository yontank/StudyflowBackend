"""API routes for the FastAPI application."""

from fastapi import APIRouter

from app.api.routes import courses, login, questions, users, utils

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(courses.router)
api_router.include_router(questions.router)
