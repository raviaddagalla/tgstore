"""
TGStore — Telegram as an infinite BLOB store
FastAPI + Telethon + MongoDB
"""

from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import connect_db, disconnect_db
from backend.telegram_client import start_client, stop_client
from backend.routes.files import router as files_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)

cfg = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    await start_client()
    yield
    await stop_client()
    await disconnect_db()


app = FastAPI(
    title="TGStore",
    description="Telegram as an infinite BLOB store for your family",
    version="1.0.0",
    lifespan=lifespan,
)

# ─── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── API routes ───────────────────────────────────────────────────────────────
app.include_router(files_router)


# ─── Health check ─────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "service": "TGStore"}


# ─── Serve frontend (SPA) ─────────────────────────────────────────────────────
frontend_dir = Path(__file__).parent.parent / "frontend"

if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        index = frontend_dir / "index.html"
        if index.exists():
            return FileResponse(str(index))
        raise HTTPException(404, "Frontend not found")
