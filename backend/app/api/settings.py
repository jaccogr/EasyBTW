import json
import os
from datetime import date
from pathlib import Path

import aiosqlite
from fastapi import APIRouter, Body, Depends, Request

from app.database import get_db, get_setting, set_setting
from app.dependencies import require_unlocked
from app.exceptions import StoragePathError
from app.schemas.invoice import DashboardStats
from app.schemas.settings import (
    BrowseRequest,
    BrowseResponse,
    BrowseEntry,
    CaptchaConfigResponse,
    CaptchaConfigUpdate,
    CreateDirectoryRequest,
    CreateDirectoryResponse,
    SettingsResponse,
    SettingsUpdate,
    StoragePathValidation,
    StoragePathValidationResponse,
)

router = APIRouter(
    prefix="/api/settings",
    tags=["settings"],
    dependencies=[Depends(require_unlocked)],
)

SETTINGS_KEYS = [
    "storage_path", "scan_interval", "language", "organize_by",
    "scan_mode", "scan_period", "scan_date_from", "scan_date_to",
]
SETTINGS_DEFAULTS = {
    "storage_path": "",
    "scan_interval": "30",
    "language": "nl",
    "organize_by": "none",
    "scan_mode": "manual",
    "scan_period": "last_quarter",
    "scan_date_from": "",
    "scan_date_to": "",
}


async def get_scan_date_range(db: aiosqlite.Connection) -> tuple[str | None, str | None]:
    """Get the effective scan date range, dynamically computing for last_quarter.

    When scan_period is 'last_quarter', the dates are calculated at runtime
    so they always reflect the actual previous quarter — regardless of what
    was stored in the database.

    Returns (date_from, date_to) as YYYY-MM-DD strings, or (None, None).
    """
    scan_period = await get_setting(db, "scan_period") or "last_quarter"

    if scan_period == "last_quarter":
        today = date.today()
        # Current quarter: Q1=1, Q2=2, Q3=3, Q4=4
        current_quarter = (today.month - 1) // 3 + 1
        # Previous quarter
        if current_quarter == 1:
            # Previous Q4 of last year
            q_start = date(today.year - 1, 10, 1)
            q_end = date(today.year - 1, 12, 31)
        else:
            prev_q = current_quarter - 1
            q_start_month = (prev_q - 1) * 3 + 1
            q_end_month = prev_q * 3
            q_start = date(today.year, q_start_month, 1)
            # Last day of the quarter end month
            if q_end_month == 3:
                q_end = date(today.year, 3, 31)
            elif q_end_month == 6:
                q_end = date(today.year, 6, 30)
            elif q_end_month == 9:
                q_end = date(today.year, 9, 30)
            else:
                q_end = date(today.year, 12, 31)
        return q_start.isoformat(), q_end.isoformat()
    else:
        # Custom period: use stored dates
        date_from = await get_setting(db, "scan_date_from")
        date_to = await get_setting(db, "scan_date_to")
        return date_from or None, date_to or None


async def get_excluded_suppliers(db: aiosqlite.Connection) -> list[str]:
    """Load the excluded suppliers list from settings."""
    raw = await get_setting(db, "excluded_suppliers")
    if not raw:
        return []
    try:
        result = json.loads(raw)
        return result if isinstance(result, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


@router.get("/excluded-suppliers")
async def get_excluded_suppliers_endpoint(
    db: aiosqlite.Connection = Depends(get_db),
) -> list[str]:
    """Get the list of excluded supplier names."""
    return await get_excluded_suppliers(db)


@router.put("/excluded-suppliers")
async def update_excluded_suppliers(
    suppliers: list[str] = Body(..., embed=True),
    db: aiosqlite.Connection = Depends(get_db),
) -> list[str]:
    """Replace the excluded suppliers list."""
    cleaned = sorted(set(s.strip() for s in suppliers if s.strip()))
    await set_setting(db, "excluded_suppliers", json.dumps(cleaned))
    return cleaned


@router.get("/stats", response_model=DashboardStats)
async def dashboard_stats(
    db: aiosqlite.Connection = Depends(get_db),
) -> DashboardStats:
    """Get dashboard statistics."""
    from datetime import datetime

    now = datetime.now()
    month_start = now.strftime("%Y-%m-01")
    today = now.strftime("%Y-%m-%d")

    excluded = await get_excluded_suppliers(db)
    excl_clause = ""
    excl_params: list = []
    if excluded:
        placeholders = ", ".join("?" for _ in excluded)
        excl_clause = f" AND supplier_name NOT IN ({placeholders})"
        excl_params = list(excluded)

    # Invoices this month
    cursor = await db.execute(
        f"SELECT COUNT(*) FROM invoices WHERE invoice_date >= ?{excl_clause}",
        [month_start] + excl_params,
    )
    invoices_this_month = (await cursor.fetchone())[0]

    # Invoices today
    cursor = await db.execute(
        f"SELECT COUNT(*) FROM invoices WHERE date(created_at) = ?{excl_clause}",
        [today] + excl_params,
    )
    invoices_today = (await cursor.fetchone())[0]

    # Active portals
    cursor = await db.execute(
        "SELECT COUNT(*) FROM portals WHERE is_active = 1"
    )
    active_portals = (await cursor.fetchone())[0]

    # Active email accounts
    cursor = await db.execute(
        "SELECT COUNT(*) FROM email_configs WHERE is_active = 1"
    )
    active_email_accounts = (await cursor.fetchone())[0]

    return DashboardStats(
        invoices_this_month=invoices_this_month,
        invoices_today=invoices_today,
        active_portals=active_portals,
        active_email_accounts=active_email_accounts,
        next_scan_at=None,
    )


@router.get("", response_model=SettingsResponse)
async def get_settings(
    db: aiosqlite.Connection = Depends(get_db),
) -> SettingsResponse:
    """Get all user settings."""
    values = {}
    for key in SETTINGS_KEYS:
        val = await get_setting(db, key)
        values[key] = val if val is not None else SETTINGS_DEFAULTS[key]
    return SettingsResponse(
        storage_path=values["storage_path"],
        scan_interval=int(values["scan_interval"]),
        language=values["language"],
        organize_by=values["organize_by"],
        scan_mode=values["scan_mode"],
        scan_period=values["scan_period"],
        scan_date_from=values["scan_date_from"] or None,
        scan_date_to=values["scan_date_to"] or None,
    )


@router.put("", response_model=SettingsResponse)
async def update_settings(
    body: SettingsUpdate,
    db: aiosqlite.Connection = Depends(get_db),
) -> SettingsResponse:
    """Update user settings."""
    if body.storage_path is not None:
        # Validate the path
        resolved = Path(body.storage_path).resolve()
        if not resolved.is_dir():
            raise StoragePathError(
                detail=f"Path does not exist: {resolved}",
                user_message="De opgegeven map bestaat niet.",
                user_action="Maak de map eerst aan of kies een bestaande map.",
            )
        if not os.access(resolved, os.W_OK):
            raise StoragePathError(
                detail=f"Path not writable: {resolved}",
                user_message="De opgegeven map is niet schrijfbaar.",
                user_action="Controleer de machtigingen van de map.",
            )
        await set_setting(db, "storage_path", str(resolved))

    if body.scan_interval is not None:
        await set_setting(db, "scan_interval", str(body.scan_interval))

    if body.language is not None:
        await set_setting(db, "language", body.language)

    if body.organize_by is not None:
        await set_setting(db, "organize_by", body.organize_by)

    if body.scan_mode is not None:
        await set_setting(db, "scan_mode", body.scan_mode)

    if body.scan_period is not None:
        await set_setting(db, "scan_period", body.scan_period)

    if body.scan_date_from is not None:
        await set_setting(db, "scan_date_from", body.scan_date_from)

    if body.scan_date_to is not None:
        await set_setting(db, "scan_date_to", body.scan_date_to)

    # Return updated settings
    return await get_settings(db)


@router.post("/storage-path/browse", response_model=BrowseResponse)
async def browse_directories(body: BrowseRequest) -> BrowseResponse:
    """Browse directories for folder selection."""
    home = Path.home()
    if body.path:
        target = Path(body.path).resolve()
    else:
        target = home

    if not target.is_dir():
        target = home

    # Restrict browsing to home directory to prevent filesystem reconnaissance
    if not str(target).startswith(str(home)):
        target = home

    entries: list[BrowseEntry] = []
    try:
        for item in sorted(target.iterdir()):
            # Only show directories, skip hidden files/dirs
            if item.is_dir() and not item.name.startswith("."):
                entries.append(
                    BrowseEntry(name=item.name, path=str(item), is_dir=True)
                )
    except PermissionError:
        pass

    parent = target.parent if target != target.parent else None

    return BrowseResponse(
        current_path=str(target),
        parent_path=str(parent) if parent else None,
        entries=entries,
        can_select=os.access(target, os.W_OK),
    )


@router.post("/storage-path/create-directory", response_model=CreateDirectoryResponse)
async def create_directory(body: CreateDirectoryRequest) -> CreateDirectoryResponse:
    """Create a new directory inside a parent path."""
    name = body.name.strip()
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise StoragePathError(
            detail=f"Invalid directory name: {name}",
            user_message="Ongeldige mapnaam.",
            user_action="Gebruik een naam zonder speciale tekens zoals / of \\.",
        )

    parent = Path(body.parent_path).resolve()
    if not str(parent).startswith(str(Path.home())):
        raise StoragePathError(
            detail=f"Parent outside home directory: {parent}",
            user_message="Je kunt alleen mappen aanmaken binnen je thuismap.",
            user_action="Kies een locatie binnen je thuismap.",
        )
    if not parent.is_dir():
        raise StoragePathError(
            detail=f"Parent does not exist: {parent}",
            user_message="De bovenliggende map bestaat niet.",
            user_action="Navigeer eerst naar een bestaande map.",
        )
    if not os.access(parent, os.W_OK):
        raise StoragePathError(
            detail=f"Parent not writable: {parent}",
            user_message="Je hebt geen schrijfrechten in deze map.",
            user_action="Kies een andere locatie of pas de machtigingen aan.",
        )

    new_dir = parent / name
    if new_dir.exists():
        raise StoragePathError(
            detail=f"Directory already exists: {new_dir}",
            user_message=f"De map '{name}' bestaat al.",
            user_action="Kies een andere naam of navigeer naar de bestaande map.",
        )

    new_dir.mkdir()
    return CreateDirectoryResponse(
        path=str(new_dir),
        message=f"Map '{name}' aangemaakt.",
    )


@router.post("/storage-path/validate", response_model=StoragePathValidationResponse)
async def validate_storage_path(
    body: StoragePathValidation,
) -> StoragePathValidationResponse:
    """Validate if a storage path exists and is writable."""
    try:
        resolved = Path(body.path).resolve()
    except (ValueError, OSError):
        return StoragePathValidationResponse(
            valid=False, writable=False, message="Ongeldig pad."
        )

    if not resolved.is_dir():
        return StoragePathValidationResponse(
            valid=False,
            writable=False,
            message="De map bestaat niet.",
        )

    writable = os.access(resolved, os.W_OK)
    if not writable:
        return StoragePathValidationResponse(
            valid=True,
            writable=False,
            message="De map is niet schrijfbaar. Controleer de machtigingen.",
        )

    return StoragePathValidationResponse(
        valid=True, writable=True, message="Pad is geldig en schrijfbaar."
    )


@router.get("/captcha", response_model=CaptchaConfigResponse)
async def get_captcha_config(
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> CaptchaConfigResponse:
    """Get captcha service configuration."""
    service = await get_setting(db, "captcha_service") or "none"
    api_key_enc = await get_setting(db, "captcha_api_key")
    has_key = bool(api_key_enc)
    return CaptchaConfigResponse(service=service, has_api_key=has_key)


@router.put("/captcha", response_model=CaptchaConfigResponse)
async def update_captcha_config(
    body: CaptchaConfigUpdate,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> CaptchaConfigResponse:
    """Update captcha service configuration."""
    credential_store = request.app.state.credential_store

    await set_setting(db, "captcha_service", body.service)

    if body.service == "none":
        # Remove stored key when disabling
        await set_setting(db, "captcha_api_key", "")
    elif body.api_key is not None:
        # Encrypt and store the API key
        encrypted = credential_store.encrypt(body.api_key)
        await set_setting(db, "captcha_api_key", encrypted)

    api_key_enc = await get_setting(db, "captcha_api_key")
    return CaptchaConfigResponse(
        service=body.service,
        has_api_key=bool(api_key_enc),
    )
