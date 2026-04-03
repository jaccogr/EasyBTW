from pydantic import BaseModel


class SettingsResponse(BaseModel):
    storage_path: str = ""
    scan_interval: int = 30
    language: str = "nl"
    organize_by: str = "none"  # none, year, supplier
    scan_mode: str = "manual"  # manual | auto
    scan_period: str = "last_quarter"  # last_quarter | custom
    scan_date_from: str | None = None
    scan_date_to: str | None = None


class SettingsUpdate(BaseModel):
    storage_path: str | None = None
    scan_interval: int | None = None
    language: str | None = None
    organize_by: str | None = None
    scan_mode: str | None = None
    scan_period: str | None = None
    scan_date_from: str | None = None
    scan_date_to: str | None = None


class StoragePathValidation(BaseModel):
    path: str


class StoragePathValidationResponse(BaseModel):
    valid: bool
    writable: bool
    message: str


class BrowseRequest(BaseModel):
    path: str | None = None  # None = home directory


class BrowseEntry(BaseModel):
    name: str
    path: str
    is_dir: bool


class BrowseResponse(BaseModel):
    current_path: str
    parent_path: str | None
    entries: list[BrowseEntry]
    can_select: bool  # True if current path is writable


class CreateDirectoryRequest(BaseModel):
    parent_path: str
    name: str


class CreateDirectoryResponse(BaseModel):
    path: str
    message: str


class CaptchaConfigResponse(BaseModel):
    service: str = "none"  # "none" | "2captcha"
    has_api_key: bool = False


class CaptchaConfigUpdate(BaseModel):
    service: str  # "none" | "2captcha"
    api_key: str | None = None  # Only set when changing the key
