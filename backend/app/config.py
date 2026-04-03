from pathlib import Path

from pydantic_settings import BaseSettings


class AppConfig(BaseSettings):
    # Server
    host: str = "127.0.0.1"
    port: int = 8000
    debug: bool = False

    # Database
    db_path: str = str(Path(__file__).parent.parent.parent / "data" / "easybtw.db")

    # Playwright
    browser_headless: bool = True
    browser_timeout_ms: int = 30000

    # Scheduler
    email_scan_interval_minutes: int = 30
    portal_scrape_check_interval_minutes: int = 60

    # Static files (frontend dist)
    static_dir: str = str(Path(__file__).parent.parent.parent / "frontend" / "dist")

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000", "http://localhost:8000"]

    model_config = {"env_prefix": "EASYBTW_"}


config = AppConfig()
