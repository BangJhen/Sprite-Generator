"""FastAPI application factory and entrypoint for Sprite Studio."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .core.config import ALLOWED_ORIGINS, ALLOWED_ORIGIN_REGEX, refresh_env
from .db.sqlite import init_db
from .routers import characters, history, sprites, system
from .services.storage import ensure_output_root


def create_app() -> FastAPI:
    refresh_env()
    output_dir = ensure_output_root()
    init_db()

    application = FastAPI(title="Sprite Studio API", version="0.1.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_origin_regex=ALLOWED_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.mount("/files", StaticFiles(directory=str(output_dir)), name="files")
    application.include_router(system.router)
    application.include_router(characters.router)
    application.include_router(sprites.router)
    application.include_router(history.router)
    return application


app = create_app()
