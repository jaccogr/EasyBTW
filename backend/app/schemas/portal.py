from pydantic import BaseModel, field_validator, model_validator

from app.utils.url_validation import validate_url_safe


class ScrapeStep(BaseModel):
    action: str  # fill, click, click_text, wait, wait_for, navigate, download_pdf, download_all_pdfs, screenshot, wait_for_email, follow_email_link
    selector: str | None = None
    value: str | None = None
    description: str | None = None
    timeout_ms: int = 30000
    optional: bool = False  # If True, continue on failure instead of aborting

    @model_validator(mode="after")
    def validate_navigate_url(self) -> "ScrapeStep":
        """Validate URLs in navigate actions to prevent SSRF."""
        if self.action == "navigate" and self.value:
            # Skip template variables (e.g. {{url}}) — validated at runtime
            if "{{" not in self.value:
                validate_url_safe(self.value)
        return self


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
        return validate_url_safe(v)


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
        return validate_url_safe(v)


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
