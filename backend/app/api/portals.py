import logging
from pathlib import Path

import aiosqlite
from fastapi import APIRouter, Depends, Request

from app.database import get_db, get_setting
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
        "SELECT action, selector, value, description, timeout_ms "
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
            "INSERT INTO scrape_instructions (portal_id, step_order, action, selector, value, description, timeout_ms) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (portal_id, i, step.action, step.selector, step.value, step.description, step.timeout_ms),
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
            "INSERT INTO scrape_instructions (portal_id, step_order, action, selector, value, description, timeout_ms) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (portal_id, i, step.action, step.selector, step.value, step.description, step.timeout_ms),
        )

    await db.execute(
        "UPDATE portals SET updated_at = datetime('now') WHERE id = ?", (portal_id,)
    )
    await db.commit()
    return await _get_portal_with_instructions(db, portal_id)


@router.post("/{portal_id}/scrape", response_model=ScrapeStatusResponse)
async def trigger_scrape(
    portal_id: int,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> ScrapeStatusResponse:
    """Manually trigger a scrape for a portal."""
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
            "SELECT imap_server, imap_port, username_encrypted, password_encrypted "
            "FROM email_configs WHERE is_active = 1 LIMIT 1"
        )
        email_row = await cursor.fetchone()
        if email_row:
            email_config = {
                "imap_server": email_row["imap_server"],
                "imap_port": email_row["imap_port"],
                "username": credential_store.decrypt(email_row["username_encrypted"]),
                "password": credential_store.decrypt(email_row["password_encrypted"]),
            }

    try:
        result = await scraper.scrape_portal(
            instructions=instructions,
            credentials=credentials,
            storage_path=storage_path,
            portal_name=portal.name,
            organize_by=organize_by,
            portal_id=portal_id,
            email_config=email_config,
        )
    except Exception as e:
        result = {
            "status": "error",
            "steps_completed": 0,
            "invoices_found": 0,
            "error_message": str(e),
            "screenshot_path": None,
            "invoices": [],
        }

    # Save downloaded invoices to database
    for inv in result.get("invoices", []):
        await db.execute(
            "INSERT INTO invoices (source_type, source_id, supplier_name, invoice_date, "
            "original_filename, stored_filename, stored_path, file_size_bytes, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                inv["source_type"], inv["source_id"], inv["supplier_name"],
                inv["invoice_date"], inv.get("original_filename"),
                inv["stored_filename"], inv["stored_path"],
                inv.get("file_size_bytes"), inv["status"],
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

    if result["status"] == "error":
        raise ScraperError(
            detail=result.get("error_message", "Unknown error"),
            user_message=f"Scrape mislukt bij stap {result['steps_completed']}: {result.get('error_message', '')}",
            user_action="Controleer de portal-instellingen en scrape-instructies.",
        )

    return ScrapeStatusResponse(
        portal_id=portal_id,
        status=result["status"],
        steps_completed=result["steps_completed"],
        total_steps=len(portal.instructions),
        invoices_found=result["invoices_found"],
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
