import logging
from pathlib import Path

import aiosqlite
from fastapi import APIRouter, Depends, Request

from app.database import get_db, get_setting
from app.api.settings import get_excluded_suppliers, get_scan_date_range
from app.dependencies import require_unlocked
from app.exceptions import AppError, EmailConnectionError
from app.schemas.auth import MessageResponse
from app.schemas.email_config import (
    EMAIL_PRESETS,
    EmailConfigCreate,
    EmailConfigResponse,
    EmailConfigUpdate,
    EmailPresetResponse,
    EmailTestResponse,
)
from app.services.email_scanner import EmailScanner

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/email",
    tags=["email"],
    dependencies=[Depends(require_unlocked)],
)


@router.get("/presets", response_model=list[EmailPresetResponse])
async def get_presets() -> list[EmailPresetResponse]:
    """Get available email provider presets."""
    return [
        EmailPresetResponse(key=key, **preset) for key, preset in EMAIL_PRESETS.items()
    ]


@router.get("/configs", response_model=list[EmailConfigResponse])
async def list_configs(
    db: aiosqlite.Connection = Depends(get_db),
) -> list[EmailConfigResponse]:
    """List all email configurations."""
    cursor = await db.execute(
        "SELECT id, name, imap_server, imap_port, username, folders, "
        "is_active, last_scan_at, created_at, updated_at FROM email_configs"
    )
    rows = await cursor.fetchall()
    return [
        EmailConfigResponse(
            id=row["id"],
            name=row["name"],
            imap_server=row["imap_server"],
            imap_port=row["imap_port"],
            username=row["username"],
            folders=row["folders"],
            is_active=bool(row["is_active"]),
            last_scan_at=row["last_scan_at"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
        for row in rows
    ]


@router.post("/configs", response_model=EmailConfigResponse)
async def create_config(
    body: EmailConfigCreate,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> EmailConfigResponse:
    """Create a new email configuration."""
    credential_store = request.app.state.credential_store

    # Apply preset if specified
    imap_server = body.imap_server
    imap_port = body.imap_port
    if body.preset and body.preset in EMAIL_PRESETS:
        preset = EMAIL_PRESETS[body.preset]
        imap_server = preset["imap_server"]
        imap_port = preset["imap_port"]

    password_encrypted = credential_store.encrypt(body.password)

    cursor = await db.execute(
        "INSERT INTO email_configs (name, imap_server, imap_port, username, password_encrypted, folders) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (body.name, imap_server, imap_port, body.username, password_encrypted, body.folders),
    )
    await db.commit()
    config_id = cursor.lastrowid

    cursor = await db.execute(
        "SELECT id, name, imap_server, imap_port, username, folders, "
        "is_active, last_scan_at, created_at, updated_at FROM email_configs WHERE id = ?",
        (config_id,),
    )
    row = await cursor.fetchone()
    return EmailConfigResponse(
        id=row["id"],
        name=row["name"],
        imap_server=row["imap_server"],
        imap_port=row["imap_port"],
        username=row["username"],
        folders=row["folders"],
        is_active=bool(row["is_active"]),
        last_scan_at=row["last_scan_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.put("/configs/{config_id}", response_model=EmailConfigResponse)
async def update_config(
    config_id: int,
    body: EmailConfigUpdate,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> EmailConfigResponse:
    """Update an email configuration."""
    cursor = await db.execute("SELECT id FROM email_configs WHERE id = ?", (config_id,))
    if not await cursor.fetchone():
        raise AppError(404, "Config not found", "Email configuratie niet gevonden.", "Controleer het ID.")

    updates = []
    params = []
    if body.name is not None:
        updates.append("name = ?")
        params.append(body.name)
    if body.imap_server is not None:
        updates.append("imap_server = ?")
        params.append(body.imap_server)
    if body.imap_port is not None:
        updates.append("imap_port = ?")
        params.append(body.imap_port)
    if body.username is not None:
        updates.append("username = ?")
        params.append(body.username)
    if body.password is not None:
        credential_store = request.app.state.credential_store
        updates.append("password_encrypted = ?")
        params.append(credential_store.encrypt(body.password))
    if body.folders is not None:
        updates.append("folders = ?")
        params.append(body.folders)
    if body.is_active is not None:
        updates.append("is_active = ?")
        params.append(int(body.is_active))

    if updates:
        updates.append("updated_at = datetime('now')")
        params.append(config_id)
        await db.execute(
            f"UPDATE email_configs SET {', '.join(updates)} WHERE id = ?", params
        )
        await db.commit()

    cursor = await db.execute(
        "SELECT id, name, imap_server, imap_port, username, folders, "
        "is_active, last_scan_at, created_at, updated_at FROM email_configs WHERE id = ?",
        (config_id,),
    )
    row = await cursor.fetchone()
    return EmailConfigResponse(
        id=row["id"],
        name=row["name"],
        imap_server=row["imap_server"],
        imap_port=row["imap_port"],
        username=row["username"],
        folders=row["folders"],
        is_active=bool(row["is_active"]),
        last_scan_at=row["last_scan_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.delete("/configs/{config_id}", response_model=MessageResponse)
async def delete_config(
    config_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Delete an email configuration."""
    cursor = await db.execute("SELECT id FROM email_configs WHERE id = ?", (config_id,))
    if not await cursor.fetchone():
        raise AppError(404, "Config not found", "Email configuratie niet gevonden.", "Controleer het ID.")

    await db.execute("DELETE FROM email_configs WHERE id = ?", (config_id,))
    await db.commit()
    return MessageResponse(message="Email configuratie verwijderd.")


@router.post("/configs/{config_id}/test", response_model=EmailTestResponse)
async def test_connection(
    config_id: int,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> EmailTestResponse:
    """Test email connection."""
    cursor = await db.execute(
        "SELECT imap_server, imap_port, username, password_encrypted FROM email_configs WHERE id = ?",
        (config_id,),
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(404, "Config not found", "Email configuratie niet gevonden.", "Controleer het ID.")

    credential_store = request.app.state.credential_store
    password = credential_store.decrypt(row["password_encrypted"])

    scanner = EmailScanner(row["imap_server"], row["imap_port"], row["username"], password)
    success, message, folders = scanner.test_connection()

    if not success:
        raise EmailConnectionError(detail=message, user_message=message, user_action="Controleer de instellingen.")

    return EmailTestResponse(success=True, message=message, folders=folders)


@router.post("/configs/{config_id}/scan", response_model=MessageResponse)
async def trigger_scan(
    config_id: int,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Manually trigger an email scan for a specific config."""
    cursor = await db.execute(
        "SELECT * FROM email_configs WHERE id = ?", (config_id,)
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(404, "Config not found", "Email configuratie niet gevonden.", "Controleer het ID.")

    credential_store = request.app.state.credential_store
    password = credential_store.decrypt(row["password_encrypted"])

    storage_path_str = await get_setting(db, "storage_path")
    if not storage_path_str:
        raise AppError(
            400,
            "Storage path not configured",
            "Er is geen opslagmap ingesteld.",
            "Stel eerst een opslagmap in via Instellingen.",
        )

    organize_by = await get_setting(db, "organize_by") or "none"
    storage_path = Path(storage_path_str)

    # Get scan period (dynamically computed for last_quarter)
    scan_date_from, scan_date_to = await get_scan_date_range(db)

    scanner = EmailScanner(row["imap_server"], row["imap_port"], row["username"], password)
    try:
        scanner.connect()
        folders = [f.strip() for f in row["folders"].split(",")]
        results = scanner.scan_for_invoices(
            folders=folders,
            since_uid=row["last_scan_uid"],
            storage_path=storage_path,
            organize_by=organize_by,
            source_id=config_id,
            date_from=scan_date_from,
            date_to=scan_date_to,
        )
    except Exception as e:
        raise EmailConnectionError(
            detail=str(e),
            user_message=f"Fout bij het scannen: {e}",
            user_action="Controleer de verbinding en probeer opnieuw.",
        )
    finally:
        scanner.disconnect()

    # Insert invoices into database
    excluded = await get_excluded_suppliers(db)
    latest_uid = row["last_scan_uid"]
    saved_count = 0
    for inv in results:
        # Skip excluded suppliers and clean up their saved files
        if inv["supplier_name"] in excluded:
            try:
                stored = Path(inv["stored_path"])
                if stored.exists():
                    stored.unlink()
            except OSError:
                pass
            if inv.get("email_uid"):
                latest_uid = inv["email_uid"]
            continue

        # Check for duplicate
        cursor = await db.execute(
            "SELECT id FROM invoices WHERE source_type = ? AND source_id = ? AND email_uid = ?",
            (inv["source_type"], inv["source_id"], inv["email_uid"]),
        )
        if await cursor.fetchone():
            continue

        file_hash = inv.get("file_hash")
        if file_hash:
            dup = await db.execute(
                "SELECT id FROM invoices WHERE file_hash = ?", (file_hash,)
            )
            if await dup.fetchone():
                continue

        saved_count += 1
        await db.execute(
            "INSERT INTO invoices (source_type, source_id, supplier_name, invoice_date, "
            "original_filename, stored_filename, stored_path, file_size_bytes, file_hash, "
            "email_subject, email_from, email_uid, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                inv["source_type"], inv["source_id"], inv["supplier_name"],
                inv["invoice_date"], inv["original_filename"], inv["stored_filename"],
                inv["stored_path"], inv["file_size_bytes"], file_hash, inv["email_subject"],
                inv["email_from"], inv["email_uid"], inv["status"],
            ),
        )
        if inv.get("email_uid"):
            latest_uid = inv["email_uid"]

    # Update last scan timestamp and UID
    await db.execute(
        "UPDATE email_configs SET last_scan_at = datetime('now'), last_scan_uid = ?, "
        "updated_at = datetime('now') WHERE id = ?",
        (latest_uid, config_id),
    )
    await db.commit()

    skipped = len(results) - saved_count
    msg = f"Scan voltooid. {saved_count} facturen gevonden."
    if skipped > 0:
        msg += f" ({skipped} uitgesloten)"
    return MessageResponse(message=msg)
