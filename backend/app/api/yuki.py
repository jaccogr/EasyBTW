"""Yuki integration API endpoints.

Provides:
- GET/PUT /api/yuki/config — manage Yuki API credentials
- POST /api/yuki/test — test connection
- POST /api/yuki/upload/{invoice_id} — upload single invoice
- POST /api/yuki/upload-all — bulk upload all un-uploaded invoices
"""

import logging
from pathlib import Path

import aiosqlite
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.database import get_db, get_setting, set_setting
from app.dependencies import require_unlocked
from app.exceptions import AppError
from app.schemas.auth import MessageResponse
from app.services.yuki import YukiClient

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/yuki",
    tags=["yuki"],
    dependencies=[Depends(require_unlocked)],
)


# ── Schemas ──────────────────────────────────────────────────────────

class YukiConfigResponse(BaseModel):
    is_configured: bool
    has_api_key: bool
    administration_id: str | None = None

class YukiConfigUpdate(BaseModel):
    api_key: str | None = None
    administration_id: str | None = None

class YukiTestResponse(BaseModel):
    success: bool
    message: str

class YukiUploadResponse(BaseModel):
    message: str
    uploaded: int = 0
    skipped: int = 0
    failed: int = 0


# ── Config endpoints ─────────────────────────────────────────────────

@router.get("/config", response_model=YukiConfigResponse)
async def get_yuki_config(
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> YukiConfigResponse:
    """Get Yuki configuration status."""
    api_key_enc = await get_setting(db, "yuki_api_key")
    admin_id = await get_setting(db, "yuki_administration_id")
    return YukiConfigResponse(
        is_configured=bool(api_key_enc and admin_id),
        has_api_key=bool(api_key_enc),
        administration_id=admin_id,
    )


@router.put("/config", response_model=YukiConfigResponse)
async def update_yuki_config(
    body: YukiConfigUpdate,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> YukiConfigResponse:
    """Update Yuki API credentials (encrypted storage)."""
    credential_store = request.app.state.credential_store

    if body.api_key is not None:
        if body.api_key:
            encrypted = credential_store.encrypt(body.api_key)
            await set_setting(db, "yuki_api_key", encrypted)
        else:
            await set_setting(db, "yuki_api_key", "")

    if body.administration_id is not None:
        await set_setting(db, "yuki_administration_id", body.administration_id)

    return await get_yuki_config(request, db)


# ── Test endpoint ────────────────────────────────────────────────────

@router.post("/test", response_model=YukiTestResponse)
async def test_yuki_connection(
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> YukiTestResponse:
    """Test the Yuki API connection."""
    client = await _get_yuki_client(request, db)
    success, message = client.test_connection()
    if not success:
        raise AppError(400, "Yuki connection failed", message, "Controleer je API-sleutel en Archief-rechten.")
    return YukiTestResponse(success=True, message=message)


# ── Upload endpoints ─────────────────────────────────────────────────

@router.post("/upload/{invoice_id}", response_model=YukiUploadResponse)
async def upload_single_invoice(
    invoice_id: int,
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> YukiUploadResponse:
    """Upload a single invoice to Yuki."""
    client = await _get_yuki_client(request, db)

    cursor = await db.execute(
        "SELECT id, stored_path, stored_filename, supplier_name, invoice_date, yuki_doc_id "
        "FROM invoices WHERE id = ?",
        (invoice_id,),
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(404, "Invoice not found", "Factuur niet gevonden.", "Controleer het ID.")

    if row["yuki_doc_id"]:
        return YukiUploadResponse(
            message=f"Factuur al geüpload naar Yuki (doc: {row['yuki_doc_id']}).",
            uploaded=0, skipped=1,
        )

    pdf_path = Path(row["stored_path"])
    if not pdf_path.exists():
        raise AppError(
            404, "PDF not found",
            f"PDF bestand niet gevonden: {row['stored_filename']}",
            "Het bestand is mogelijk verplaatst of verwijderd.",
        )

    try:
        client.authenticate()
        doc_id = client.upload_document(pdf_path, row["stored_filename"])

        await db.execute(
            "UPDATE invoices SET yuki_doc_id = ?, yuki_uploaded_at = datetime('now') WHERE id = ?",
            (doc_id, invoice_id),
        )
        await db.commit()

        return YukiUploadResponse(
            message=f"Factuur geüpload naar Yuki ({row['supplier_name']} - {row['invoice_date']}).",
            uploaded=1,
        )
    except Exception as e:
        logger.error("Yuki upload failed for invoice %d: %s", invoice_id, e)
        raise AppError(500, "Upload failed", str(e), "Probeer het later opnieuw.")


@router.post("/upload-all", response_model=YukiUploadResponse)
async def upload_all_invoices(
    request: Request,
    db: aiosqlite.Connection = Depends(get_db),
) -> YukiUploadResponse:
    """Upload all un-uploaded invoices to Yuki."""
    client = await _get_yuki_client(request, db)

    # Get scan period for filtering
    from app.api.settings import get_scan_date_range
    date_from, date_to = await get_scan_date_range(db)

    # Find invoices not yet uploaded to Yuki, within scan period
    query = "SELECT id, stored_path, stored_filename, supplier_name, invoice_date FROM invoices WHERE yuki_doc_id IS NULL"
    params: list = []
    if date_from:
        query += " AND invoice_date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND invoice_date <= ?"
        params.append(date_to)
    query += " ORDER BY invoice_date"

    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()

    if not rows:
        return YukiUploadResponse(message="Geen nieuwe facturen om te uploaden.", uploaded=0)

    # Authenticate once for the batch
    try:
        client.authenticate()
    except Exception as e:
        raise AppError(500, "Auth failed", str(e), "Controleer je Yuki API-sleutel.")

    uploaded = 0
    skipped = 0
    failed = 0

    for row in rows:
        pdf_path = Path(row["stored_path"])
        if not pdf_path.exists():
            logger.warning("PDF missing for invoice %d: %s", row["id"], row["stored_path"])
            skipped += 1
            continue

        try:
            doc_id = client.upload_document(pdf_path, row["stored_filename"])
            await db.execute(
                "UPDATE invoices SET yuki_doc_id = ?, yuki_uploaded_at = datetime('now') WHERE id = ?",
                (doc_id, row["id"]),
            )
            uploaded += 1
            logger.info(
                "Uploaded to Yuki: %s - %s (doc_id=%s)",
                row["supplier_name"], row["invoice_date"], doc_id,
            )
        except Exception as e:
            logger.error("Failed to upload invoice %d to Yuki: %s", row["id"], e)
            failed += 1

    await db.commit()

    msg = f"{uploaded} facturen geüpload naar Yuki."
    if skipped:
        msg += f" {skipped} overgeslagen (bestand niet gevonden)."
    if failed:
        msg += f" {failed} mislukt."
    return YukiUploadResponse(message=msg, uploaded=uploaded, skipped=skipped, failed=failed)


# ── Helpers ──────────────────────────────────────────────────────────

async def _get_yuki_client(request, db: aiosqlite.Connection) -> YukiClient:
    """Create a YukiClient from stored credentials."""
    credential_store = request.app.state.credential_store
    api_key_enc = await get_setting(db, "yuki_api_key")
    admin_id = await get_setting(db, "yuki_administration_id")

    if not api_key_enc or not admin_id:
        raise AppError(
            400, "Yuki not configured",
            "Yuki is nog niet ingesteld.",
            "Voer je API-sleutel en Administratie-ID in bij Yuki-instellingen.",
        )

    try:
        api_key = credential_store.decrypt(api_key_enc)
    except Exception:
        raise AppError(
            400, "Decryption failed",
            "Kan Yuki API-sleutel niet ontsleutelen.",
            "Stel de API-sleutel opnieuw in.",
        )

    return YukiClient(api_key, admin_id)
