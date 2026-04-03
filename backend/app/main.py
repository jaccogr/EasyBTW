import logging
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.config import config
from app.database import init_db
from app.services.credential_store import CredentialStore
from app.services.portal_scraper import PortalScraper
from app.services.scheduler import ScanScheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def _auto_unlock_if_no_password(credential_store: CredentialStore, db_path: str) -> None:
    """Auto-unlock the credential store if password_required is false."""
    try:
        async with aiosqlite.connect(db_path) as db:
            cursor = await db.execute("SELECT value FROM settings WHERE key = 'password_required'")
            row = await cursor.fetchone()
            if not row or row[0] != "false":
                return

            cursor = await db.execute("SELECT value FROM settings WHERE key = 'master_password_salt'")
            salt_row = await cursor.fetchone()
            cursor = await db.execute("SELECT value FROM settings WHERE key = 'master_password_verify'")
            verify_row = await cursor.fetchone()

            if salt_row and verify_row:
                if credential_store.auto_unlock(salt_row[0], verify_row[0]):
                    logger.info("Auto-unlocked (no password required)")
                else:
                    logger.warning("Auto-unlock failed")
    except Exception as e:
        logger.warning("Could not auto-unlock: %s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle: startup and shutdown."""
    # Startup
    logger.info("Starting EasyBTW backend...")
    await init_db()

    app.state.db_path = config.db_path
    app.state.credential_store = CredentialStore(db_path=config.db_path)
    app.state.portal_scraper = PortalScraper()
    app.state.scan_scheduler = ScanScheduler()
    app.state.scan_scheduler.init_app(app)
    app.state.scan_scheduler.start(
        email_interval_minutes=config.email_scan_interval_minutes,
        portal_check_interval_minutes=config.portal_scrape_check_interval_minutes,
    )

    # Auto-unlock if no password is required
    await _auto_unlock_if_no_password(app.state.credential_store, config.db_path)

    logger.info("EasyBTW backend started on %s:%d", config.host, config.port)
    yield

    # Shutdown
    logger.info("Shutting down EasyBTW backend...")
    app.state.scan_scheduler.stop()
    await app.state.portal_scraper.stop()
    app.state.credential_store.lock()
    logger.info("EasyBTW backend stopped.")


app = FastAPI(
    title="EasyBTW",
    description="Automatische Factuur Manager",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS: only localhost origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all API routes
app.include_router(api_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for unhandled exceptions."""
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "user_message": "Er is een onverwachte fout opgetreden.",
            "user_action": "Probeer het opnieuw. Als het probleem aanhoudt, herstart de applicatie.",
        },
    )


@app.get("/api/health")
async def health_check() -> dict:
    """Health check endpoint."""
    return {"status": "ok", "version": "1.0.0"}


# Static file serving: mount frontend/dist if it exists
_static_dir = Path(config.static_dir)
if _static_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_static_dir / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        """Serve the SPA index.html for all non-API routes."""
        file_path = _static_dir / full_path
        if file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(_static_dir / "index.html"))
