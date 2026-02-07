from pydantic import BaseModel, field_validator
from urllib.parse import urlparse


class ScrapeStep(BaseModel):
    action: str  # fill, click, wait, wait_for, navigate, download_pdf, download_all_pdfs, screenshot
    selector: str | None = None
    value: str | None = None
    description: str | None = None
    timeout_ms: int = 30000


class PortalCreate(BaseModel):
    name: str
    login_url: str
    username: str
    password: str = ""
    scrape_interval_days: int = 30
    instructions: list[ScrapeStep] = []

    @field_validator("login_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        parsed = urlparse(v)
        if parsed.scheme != "https":
            raise ValueError("Alleen HTTPS URLs zijn toegestaan.")
        # Block private IP ranges (SSRF prevention)
        hostname = parsed.hostname or ""
        if hostname in ("localhost", "127.0.0.1", "0.0.0.0") or hostname.startswith(
            ("10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.20.",
             "172.21.", "172.22.", "172.23.", "172.24.", "172.25.", "172.26.",
             "172.27.", "172.28.", "172.29.", "172.30.", "172.31.", "192.168.")
        ):
            raise ValueError("Privé IP-adressen zijn niet toegestaan.")
        return v


class PortalUpdate(BaseModel):
    name: str | None = None
    login_url: str | None = None
    username: str | None = None
    password: str | None = None
    is_active: bool | None = None
    scrape_interval_days: int | None = None

    @field_validator("login_url")
    @classmethod
    def validate_url(cls, v: str | None) -> str | None:
        if v is None:
            return v
        parsed = urlparse(v)
        if parsed.scheme != "https":
            raise ValueError("Alleen HTTPS URLs zijn toegestaan.")
        hostname = parsed.hostname or ""
        if hostname in ("localhost", "127.0.0.1", "0.0.0.0") or hostname.startswith(
            ("10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.20.",
             "172.21.", "172.22.", "172.23.", "172.24.", "172.25.", "172.26.",
             "172.27.", "172.28.", "172.29.", "172.30.", "172.31.", "192.168.")
        ):
            raise ValueError("Privé IP-adressen zijn niet toegestaan.")
        return v


class InstructionsUpdate(BaseModel):
    instructions: list[ScrapeStep]


class PortalResponse(BaseModel):
    id: int
    name: str
    login_url: str
    is_active: bool
    last_scrape_at: str | None = None
    last_scrape_status: str | None = None
    scrape_interval_days: int
    instructions: list[ScrapeStep] = []
    created_at: str
    updated_at: str


class PortalTemplate(BaseModel):
    name: str
    login_url: str
    instructions: list[ScrapeStep]


class ScrapeStatusResponse(BaseModel):
    portal_id: int
    status: str  # running, success, error, idle
    steps_completed: int = 0
    total_steps: int = 0
    invoices_found: int = 0
    error_message: str | None = None


class ScrapeLogResponse(BaseModel):
    id: int
    portal_id: int
    started_at: str
    completed_at: str | None = None
    status: str
    steps_completed: int
    total_steps: int | None = None
    invoices_found: int
    error_message: str | None = None
