import asyncio
import logging
from pathlib import Path

import aiosqlite
from fastapi import APIRouter, Depends, Request

from app.config import config as app_config
from app.database import get_db, get_setting
from app.api.settings import get_excluded_suppliers, get_scan_date_range
from app.dependencies import require_unlocked
from app.exceptions import AppError, ScraperError
from app.schemas.auth import MessageResponse
from app.schemas.portal import (
    InstructionsUpdate,
    PortalCreate,
    PortalResponse,
    PortalTemplate,
    PortalUpdate,
    ScrapeLogResponse,
    ScrapeStatusResponse,
    ScrapeStep,
)
from app.services.portal_scraper import PORTAL_TEMPLATES

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/portals",
    tags=["portals"],
    dependencies=[Depends(require_unlocked)],
)


async def _get_portal_with_instructions(
    db: aiosqlite.Connection, portal_id: int
) -> PortalResponse | None:
    cursor = await db.execute(
        "SELECT id, name, login_url, is_active, last_scrape_at, last_scrape_status, "
        "scrape_interval_days, created_at, updated_at FROM portals WHERE id = ?",
        (portal_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return None

    cursor = await db.execute(
        "SELECT action, selector, value, description, timeout_ms, optional "
        "FROM scrape_instructions WHERE portal_id = ? ORDER BY step_order",
        (portal_id,),
    )
    steps = [
        ScrapeStep(
            action=s["action"],
            selector=s["selector"],
            value=s["value"],
            description=s["description"],
            timeout_ms=s["timeout_ms"],
            optional=bool(s["optional"]) if s["optional"] is not None else False,
        )
        for s in await cursor.fetchall()
    ]

    return PortalResponse(
        id=row["id"],
        name=row["name"],
        login_url=row["login_url"],
        is_active=bool(row["is_active"]),
        last_scrape_at=row["last_scrape_at"],
        last_scrape_status=row["last_scrape_status"],
        scrape_interval_days=row["scrape_interval_days"],
        instructions=steps,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("/templates", response_model=list[PortalTemplate])
async def get_templates() -> list[PortalTemplate]:
    """Get available portal templates."""
    return [
        PortalTemplate(
            name=t["name"],
            login_url=t["login_url"],
            instructions=[ScrapeStep(**s) for s in t["instructions"]],
        )
        for t in PORTAL_TEMPLATES.values()
    ]


@router.get("", response_model=list[PortalResponse])
async def list_portals(
    db: aiosqlite.Connection = Depends(get_db),
) -> list[PortalResponse]:
    """List all portals with their instructions."""
    cursor = await db.execute("SELECT id FROM portals ORDER BY name")
    rows = await cursor.fetchall()
    results = []
    for row in rows:
        portal = await _get_portal_with_instructions(db, row["id"])
        if portal:
            results.append(portal)
    return results


@router.post("", response_model=PortalResponse)
async def create_portal(
    body: PortalCreate,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> PortalResponse:
    """Create a new portal with scrape instructions."""
    credential_store = request.app.state.credential_store

    username_encrypted = credential_store.encrypt(body.username)
    password_encrypted = credential_store.encrypt(body.password)

    cursor = await db.execute(
        "INSERT INTO portals (name, login_url, username_encrypted, password_encrypted, scrape_interval_days) "
        "VALUES (?, ?, ?, ?, ?)",
        (body.name, body.login_url, username_encrypted, password_encrypted, body.scrape_interval_days),
    )
    portal_id = cursor.lastrowid

    # Insert instructions
    for i, step in enumerate(body.instructions):
        await db.execute(
            "INSERT INTO scrape_instructions (portal_id, step_order, action, selector, value, description, timeout_ms, optional) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (portal_id, i, step.action, step.selector, step.value, step.description, step.timeout_ms, int(step.optional)),
        )

    await db.commit()
    return await _get_portal_with_instructions(db, portal_id)


@router.get("/{portal_id}", response_model=PortalResponse)
async def get_portal(
    portal_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> PortalResponse:
    """Get portal details with instructions."""
    portal = await _get_portal_with_instructions(db, portal_id)
    if not portal:
        raise AppError(404, "Portal not found", "Portal niet gevonden.", "Controleer het ID.")
    return portal


@router.put("/{portal_id}", response_model=PortalResponse)
async def update_portal(
    portal_id: int,
    body: PortalUpdate,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> PortalResponse:
    """Update portal configuration."""
    existing = await _get_portal_with_instructions(db, portal_id)
    if not existing:
        raise AppError(404, "Portal not found", "Portal niet gevonden.", "Controleer het ID.")

    credential_store = request.app.state.credential_store
    updates = []
    params = []

    if body.name is not None:
        updates.append("name = ?")
        params.append(body.name)
    if body.login_url is not None:
        updates.append("login_url = ?")
        params.append(body.login_url)
    if body.username is not None:
        updates.append("username_encrypted = ?")
        params.append(credential_store.encrypt(body.username))
    if body.password is not None:
        updates.append("password_encrypted = ?")
        params.append(credential_store.encrypt(body.password))
    if body.is_active is not None:
        updates.append("is_active = ?")
        params.append(int(body.is_active))
    if body.scrape_interval_days is not None:
        updates.append("scrape_interval_days = ?")
        params.append(body.scrape_interval_days)

    if updates:
        updates.append("updated_at = datetime('now')")
        params.append(portal_id)
        await db.execute(
            f"UPDATE portals SET {', '.join(updates)} WHERE id = ?", params
        )
        await db.commit()

    return await _get_portal_with_instructions(db, portal_id)


@router.delete("/{portal_id}", response_model=MessageResponse)
async def delete_portal(
    portal_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Delete a portal and its instructions."""
    cursor = await db.execute("SELECT id FROM portals WHERE id = ?", (portal_id,))
    if not await cursor.fetchone():
        raise AppError(404, "Portal not found", "Portal niet gevonden.", "Controleer het ID.")

    await db.execute("DELETE FROM portals WHERE id = ?", (portal_id,))
    await db.commit()
    return MessageResponse(message="Portal verwijderd.")


@router.put("/{portal_id}/instructions", response_model=PortalResponse)
async def update_instructions(
    portal_id: int,
    body: InstructionsUpdate,
    db: aiosqlite.Connection = Depends(get_db),
) -> PortalResponse:
    """Replace all scrape instructions for a portal."""
    cursor = await db.execute("SELECT id FROM portals WHERE id = ?", (portal_id,))
    if not await cursor.fetchone():
        raise AppError(404, "Portal not found", "Portal niet gevonden.", "Controleer het ID.")

    # Delete existing instructions
    await db.execute("DELETE FROM scrape_instructions WHERE portal_id = ?", (portal_id,))

    # Insert new instructions
    for i, step in enumerate(body.instructions):
        await db.execute(
            "INSERT INTO scrape_instructions (portal_id, step_order, action, selector, value, description, timeout_ms, optional) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (portal_id, i, step.action, step.selector, step.value, step.description, step.timeout_ms, int(step.optional)),
        )

    await db.execute(
        "UPDATE portals SET updated_at = datetime('now') WHERE id = ?", (portal_id,)
    )
    await db.commit()
    return await _get_portal_with_instructions(db, portal_id)


async def _run_scrape_background(
    scraper,
    instructions: list[dict],
    credentials: dict[str, str],
    storage_path: Path,
    portal_name: str,
    organize_by: str,
    portal_id: int,
    email_config: dict | None,
    captcha_api_key: str | None,
    log_id: int,
) -> None:
    """Run a portal scrape in the background and update the database when done.

    Uses its own database connection since the request connection is closed
    after the HTTP response is sent.
    """
    # Get scan date range for filtering downloads at the source
    try:
        async with aiosqlite.connect(app_config.db_path) as _db:
            _db.row_factory = aiosqlite.Row
            scan_date_from, scan_date_to = await get_scan_date_range(_db)
        logger.info('Portal %s: filtering downloads to %s - %s', portal_name, scan_date_from, scan_date_to)
    except Exception:
        scan_date_from, scan_date_to = None, None

    try:
        result = await asyncio.wait_for(
            scraper.scrape_portal(
                instructions=instructions,
                credentials=credentials,
                storage_path=storage_path,
                portal_name=portal_name,
                organize_by=organize_by,
                portal_id=portal_id,
                email_config=email_config,
                captcha_api_key=captcha_api_key,
                date_from=scan_date_from,
                date_to=scan_date_to,
            ),
            timeout=300,  # 5 minute max per portal
        )
    except asyncio.TimeoutError:
        result = {
            "status": "error",
            "steps_completed": 0,
            "invoices_found": 0,
            "error_message": "Scrape duurde te lang (max 5 minuten). Probeer het later opnieuw.",
            "screenshot_path": None,
            "invoices": [],
        }
    except Exception as e:
        logger.error("Background scrape error for %s: %s", portal_name, e)
        result = {
            "status": "error",
            "steps_completed": 0,
            "invoices_found": 0,
            "error_message": str(e),
            "screenshot_path": None,
            "invoices": [],
        }

    # Update database with own connection
    try:
        async with aiosqlite.connect(app_config.db_path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA foreign_keys=ON")

            # Fetch scan period settings to filter portal invoices by date
            # Get scan period (dynamically computed for last_quarter)
            scan_date_from, scan_date_to = await get_scan_date_range(db)

            # Save downloaded invoices (skip excluded + out-of-period + duplicates by file_hash)
            excluded = await get_excluded_suppliers(db)
            for inv in result.get("invoices", []):
                if inv["supplier_name"] in excluded:
                    try:
                        stored = Path(inv["stored_path"])
                        if stored.exists():
                            stored.unlink()
                    except OSError:
                        pass
                    logger.info(
                        "Excluded supplier skipped for portal %s: %s",
                        portal_name, inv["supplier_name"],
                    )
                    continue

                # Filter by scan period (same as email scanner)
                invoice_date = inv.get("invoice_date", "")
                if scan_date_from and invoice_date and invoice_date < scan_date_from:
                    try:
                        stored = Path(inv["stored_path"])
                        if stored.exists():
                            stored.unlink()
                    except OSError:
                        pass
                    logger.info(
                        "Out-of-period invoice skipped for portal %s: date=%s < %s",
                        portal_name, invoice_date, scan_date_from,
                    )
                    continue
                if scan_date_to and invoice_date and invoice_date > scan_date_to:
                    try:
                        stored = Path(inv["stored_path"])
                        if stored.exists():
                            stored.unlink()
                    except OSError:
                        pass
                    logger.info(
                        "Out-of-period invoice skipped for portal %s: date=%s > %s",
                        portal_name, invoice_date, scan_date_to,
                    )
                    continue

                file_hash = inv.get("file_hash")
                if file_hash:
                    dup_cursor = await db.execute(
                        "SELECT id FROM invoices WHERE file_hash = ?", (file_hash,)
                    )
                    if await dup_cursor.fetchone():
                        logger.info(
                            "Duplicate skipped for portal %s: hash=%s",
                            portal_name, file_hash[:16],
                        )
                        continue
                await db.execute(
                    "INSERT INTO invoices (source_type, source_id, supplier_name, invoice_date, "
                    "original_filename, stored_filename, stored_path, file_size_bytes, file_hash, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        inv["source_type"], inv["source_id"], inv["supplier_name"],
                        inv["invoice_date"], inv.get("original_filename"),
                        inv["stored_filename"], inv["stored_path"],
                        inv.get("file_size_bytes"), file_hash, inv["status"],
                    ),
                )

            # Update scrape log
            await db.execute(
                "UPDATE scrape_logs SET completed_at = datetime('now'), status = ?, "
                "steps_completed = ?, invoices_found = ?, error_message = ?, screenshot_path = ? "
                "WHERE id = ?",
                (
                    result["status"], result["steps_completed"], result["invoices_found"],
                    result.get("error_message"), result.get("screenshot_path"), log_id,
                ),
            )

            # Update portal status
            await db.execute(
                "UPDATE portals SET last_scrape_at = datetime('now'), last_scrape_status = ?, "
                "updated_at = datetime('now') WHERE id = ?",
                (result["status"], portal_id),
            )
            await db.commit()
    except Exception as e:
        logger.error("Failed to update database after scrape for %s: %s", portal_name, e)


@router.post("/{portal_id}/scrape", response_model=ScrapeStatusResponse)
async def trigger_scrape(
    portal_id: int,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> ScrapeStatusResponse:
    """Manually trigger a scrape for a portal.

    The scrape runs in the background — this endpoint returns immediately
    with status 'running'. Use GET /{portal_id}/scrape/latest to poll
    for completion.
    """
    portal = await _get_portal_with_instructions(db, portal_id)
    if not portal:
        raise AppError(404, "Portal not found", "Portal niet gevonden.", "Controleer het ID.")

    credential_store = request.app.state.credential_store
    scraper = request.app.state.portal_scraper

    # Get credentials
    cursor = await db.execute(
        "SELECT username_encrypted, password_encrypted FROM portals WHERE id = ?",
        (portal_id,),
    )
    row = await cursor.fetchone()
    credentials = {
        "email": credential_store.decrypt(row["username_encrypted"]),
        "username": credential_store.decrypt(row["username_encrypted"]),
        "password": credential_store.decrypt(row["password_encrypted"]),
    }

    storage_path_str = await get_setting(db, "storage_path")
    if not storage_path_str:
        raise AppError(
            400, "Storage path not configured",
            "Er is geen opslagmap ingesteld.",
            "Stel eerst een opslagmap in via Instellingen.",
        )

    organize_by = await get_setting(db, "organize_by") or "none"
    storage_path = Path(storage_path_str)

    # Create scrape log
    cursor = await db.execute(
        "INSERT INTO scrape_logs (portal_id, started_at, status, total_steps) "
        "VALUES (?, datetime('now'), 'running', ?)",
        (portal_id, len(portal.instructions)),
    )
    log_id = cursor.lastrowid
    await db.commit()

    instructions = [step.model_dump() for step in portal.instructions]

    # Check if instructions contain wait_for_email — if so, fetch email config
    email_config = None
    has_email_steps = any(
        step.action == "wait_for_email" for step in portal.instructions
    )
    if has_email_steps:
        cursor = await db.execute(
            "SELECT imap_server, imap_port, username, password_encrypted "
            "FROM email_configs WHERE is_active = 1 LIMIT 1"
        )
        email_row = await cursor.fetchone()
        if email_row:
            email_config = {
                "imap_server": email_row["imap_server"],
                "imap_port": email_row["imap_port"],
                "username": email_row["username"],
                "password": credential_store.decrypt(email_row["password_encrypted"]),
            }

    # Get captcha API key if configured
    captcha_api_key_enc = await get_setting(db, "captcha_api_key")
    captcha_api_key = None
    if captcha_api_key_enc:
        try:
            captcha_api_key = credential_store.decrypt(captcha_api_key_enc)
        except Exception:
            pass

    # Launch scrape as background task — returns immediately
    asyncio.create_task(
        _run_scrape_background(
            scraper=scraper,
            instructions=instructions,
            credentials=credentials,
            storage_path=storage_path,
            portal_name=portal.name,
            organize_by=organize_by,
            portal_id=portal_id,
            email_config=email_config,
            captcha_api_key=captcha_api_key,
            log_id=log_id,
        )
    )

    return ScrapeStatusResponse(
        portal_id=portal_id,
        status="running",
        steps_completed=0,
        total_steps=len(portal.instructions),
        invoices_found=0,
    )


@router.get("/{portal_id}/scrape/latest", response_model=ScrapeLogResponse)
async def get_latest_scrape(
    portal_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> ScrapeLogResponse:
    """Get the latest scrape log for a portal. Used for polling scrape status."""
    cursor = await db.execute(
        "SELECT id, portal_id, started_at, completed_at, status, steps_completed, "
        "total_steps, invoices_found, error_message "
        "FROM scrape_logs WHERE portal_id = ? ORDER BY id DESC LIMIT 1",
        (portal_id,),
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(404, "No scrape logs", "Geen scrape logs gevonden.", "Start eerst een scan.")

    return ScrapeLogResponse(
        id=row["id"],
        portal_id=row["portal_id"],
        started_at=row["started_at"],
        completed_at=row["completed_at"],
        status=row["status"],
        steps_completed=row["steps_completed"],
        total_steps=row["total_steps"],
        invoices_found=row["invoices_found"],
        error_message=row["error_message"],
    )


@router.get("/{portal_id}/logs", response_model=list[ScrapeLogResponse])
async def get_scrape_logs(
    portal_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> list[ScrapeLogResponse]:
    """Get scrape history for a portal."""
    cursor = await db.execute("SELECT id FROM portals WHERE id = ?", (portal_id,))
    if not await cursor.fetchone():
        raise AppError(404, "Portal not found", "Portal niet gevonden.", "Controleer het ID.")

    cursor = await db.execute(
        "SELECT id, portal_id, started_at, completed_at, status, steps_completed, "
        "total_steps, invoices_found, error_message "
        "FROM scrape_logs WHERE portal_id = ? ORDER BY started_at DESC LIMIT 50",
        (portal_id,),
    )
    return [
        ScrapeLogResponse(
            id=row["id"],
            portal_id=row["portal_id"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            status=row["status"],
            steps_completed=row["steps_completed"],
            total_steps=row["total_steps"],
            invoices_found=row["invoices_found"],
            error_message=row["error_message"],
        )
        for row in await cursor.fetchall()
    ]
