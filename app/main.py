"""Archive Lens — FastAPI Application Entry Point."""
import sys
from pathlib import Path

# Add app directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, search, history, media, settings, sync, chats
from app.lib.config import get_settings
from app.lib.auth import require_auth

app = FastAPI(
    title="Archive Lens",
    description="Multimodal WhatsApp Semantic Search",
    version="0.1.0",
    docs_url="/api/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(auth.router)
app.include_router(search.router)
app.include_router(history.router)
app.include_router(media.router)
app.include_router(settings.router)
app.include_router(sync.router)
app.include_router(chats.router)

# Serve static frontend files
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

def serve_html_nocache(filename: str) -> FileResponse:
    res = FileResponse(STATIC_DIR / filename)
    res.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return res

# SPA-style routing: serve index.html for all non-API routes
@app.get("/", response_class=FileResponse)
async def serve_search():
    return serve_html_nocache("index.html")

@app.get("/login", response_class=FileResponse)
async def serve_login():
    return serve_html_nocache("login.html")

@app.get("/history", response_class=FileResponse)
async def serve_history():
    return serve_html_nocache("history.html")

@app.get("/chats", response_class=FileResponse)
async def serve_chats():
    return serve_html_nocache("chats.html")

@app.get("/media", response_class=FileResponse)
async def serve_media():
    return serve_html_nocache("media.html")

@app.get("/settings", response_class=FileResponse)
async def serve_settings():
    return serve_html_nocache("settings.html")


@app.on_event("startup")
async def startup():
    cfg = get_settings()
    from loguru import logger
    mode = "DEMO MODE" if cfg.demo_mode else "PRODUCTION MODE"
    logger.info(f"Archive Lens starting in {mode}")
    logger.info(f"LLM backend: {cfg.llm_backend}")
    if not cfg.demo_mode:
        logger.info(f"ChromaDB path: {cfg.chroma_db_path}")
        from app.lib.drive import sync_chroma_from_drive
        try:
            logger.info("Restoring vector database from Google Drive...")
            sync_chroma_from_drive()
        except Exception as e:
            logger.error(f"Failed to sync ChromaDB from Google Drive: {e}")
