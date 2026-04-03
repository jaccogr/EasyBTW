from pydantic import BaseModel


EMAIL_PRESETS = {
    "gmail": {
        "name": "Gmail",
        "imap_server": "imap.gmail.com",
        "imap_port": 993,
    },
    "outlook": {
        "name": "Outlook / Microsoft 365",
        "imap_server": "outlook.office365.com",
        "imap_port": 993,
    },
    "yahoo": {
        "name": "Yahoo Mail",
        "imap_server": "imap.mail.yahoo.com",
        "imap_port": 993,
    },
    "icloud": {
        "name": "iCloud Mail",
        "imap_server": "imap.mail.me.com",
        "imap_port": 993,
    },
}


class EmailConfigCreate(BaseModel):
    name: str
    imap_server: str
    imap_port: int = 993
    username: str
    password: str
    folders: str = "INBOX"
    preset: str | None = None  # gmail, outlook, yahoo, icloud


class EmailConfigUpdate(BaseModel):
    name: str | None = None
    imap_server: str | None = None
    imap_port: int | None = None
    username: str | None = None
    password: str | None = None
    folders: str | None = None
    is_active: bool | None = None


class EmailConfigResponse(BaseModel):
    id: int
    name: str
    imap_server: str
    imap_port: int
    username: str
    folders: str
    is_active: bool
    last_scan_at: str | None = None
    created_at: str
    updated_at: str


class EmailPresetResponse(BaseModel):
    key: str
    name: str
    imap_server: str
    imap_port: int


class EmailTestResponse(BaseModel):
    success: bool
    message: str
    folders: list[str] = []
