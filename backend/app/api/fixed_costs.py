import logging
import shutil
from datetime import date
from pathlib import Path

import aiosqlite
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse

from app.config import config
from app.database import get_db, get_setting
from app.dependencies import require_unlocked
from app.exceptions import AppError
from app.schemas.auth import MessageResponse
from app.schemas.fixed_costs import (
    FixedCostResponse,
    FixedCostSyncResponse,
    FixedCostUpdate,
)
from app.utils.file_hash import compute_file_hash
from app.utils.filename import build_fixed_cost_filename

logger = logging.getLogger(__name__)

# PDF magic bytes
PDF_MAGIC = b"%PDF"

router = APIRouter(
    prefix="/api/fixed-costs",
    tags=["fixed-costs"],
    dependencies=[Depends(require_unlocked)],
)

# Internal storage directory for uploaded PDFs
FIXED_COSTS_DIR = Path(config.db_path).parent / "fixed_costs"


def _row_to_response(row: aiosqlite.Row) -> FixedCostResponse:
    return FixedCostResponse(
        id=row["id"],
        supplier_name=row["supplier_name"],
        original_filename=row["original_filename"],
        stored_path=row["stored_path"],
        valid_from=row["valid_from"],
        valid_to=row["valid_to"],
        is_active=bool(row["is_active"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@router.get("", response_model=list[FixedCostResponse])
async def list_fixed_costs(
    db: aiosqlite.Connection = Depends(get_db),
) -> list[FixedCostResponse]:
    """List all fixed costs."""
    cursor = await db.execute(
        "SELECT * FROM fixed_costs ORDER BY supplier_name"
    )
    rows = await cursor.fetchall()
    return [_row_to_response(row) for row in rows]


@router.post("", response_model=FixedCostResponse)
async def create_fixed_cost(
    file: UploadFile = File(...),
    supplier_name: str = Form(...),
    valid_from: str = Form(...),
    valid_to: str = Form(...),
    db: aiosqlite.Connection = Depends(get_db),
) -> FixedCostResponse:
    """Upload a PDF and create a fixed cost entry."""
    # Validate PDF
    content = await file.read()
    if not content[:4].startswith(PDF_MAGIC):
        raise AppError(
            422,
            "Invalid PDF file",
            "Het geüploade bestand is geen geldig PDF-bestand.",
            "Selecteer een PDF-bestand.",
        )

    # Validate dates
    try:
        date.fromisoformat(valid_from)
        date.fromisoformat(valid_to)
    except ValueError:
        raise AppError(
            422,
            "Invalid date format",
            "Ongeldige datumnotatie.",
            "Gebruik het formaat JJJJ-MM-DD.",
        )

    if valid_from > valid_to:
        raise AppError(
            422,
            "valid_from must be before valid_to",
            "De begindatum moet voor de einddatum liggen.",
            "Controleer de datums.",
        )

    # Insert into database first to get the ID
    cursor = await db.execute(
        "INSERT INTO fixed_costs (supplier_name, original_filename, stored_path, valid_from, valid_to) "
        "VALUES (?, ?, ?, ?, ?)",
        (supplier_name.strip(), file.filename or "upload.pdf", "", valid_from, valid_to),
    )
    await db.commit()
    fc_id = cursor.lastrowid

    # Store file
    FIXED_COSTS_DIR.mkdir(parents=True, exist_ok=True)
    stored_path = FIXED_COSTS_DIR / f"{fc_id}.pdf"
    stored_path.write_bytes(content)

    # Update stored_path
    await db.execute(
        "UPDATE fixed_costs SET stored_path = ? WHERE id = ?",
        (str(stored_path), fc_id),
    )
    await db.commit()

    cursor = await db.execute("SELECT * FROM fixed_costs WHERE id = ?", (fc_id,))
    row = await cursor.fetchone()
    return _row_to_response(row)


@router.post("/sync", response_model=FixedCostSyncResponse)
async def sync_fixed_costs(
    db: aiosqlite.Connection = Depends(get_db),
) -> FixedCostSyncResponse:
    """Copy active fixed costs to the storage directory."""
    storage_path_str = await get_setting(db, "storage_path")
    if not storage_path_str:
        raise AppError(
            400,
            "Storage path not configured",
            "Er is geen opslagmap ingesteld.",
            "Stel eerst een opslagmap in via Instellingen.",
        )

    storage_path = Path(storage_path_str)
    if not storage_path.exists():
        raise AppError(
            400,
            "Storage path does not exist",
            "De opslagmap bestaat niet.",
            "Controleer de opslagmap in Instellingen.",
        )

    # Use scan period from settings (fallback to current year)
    scan_date_from = await get_setting(db, "scan_date_from")
    scan_date_to = await get_setting(db, "scan_date_to")
    if not scan_date_from:
        scan_date_from = f"{date.today().year}-01-01"
    if not scan_date_to:
        scan_date_to = f"{date.today().year}-12-31"

    # Get active fixed costs whose validity overlaps with the scan period
    # valid_to must be >= scan start AND valid_from must be <= scan end
    cursor = await db.execute(
        "SELECT * FROM fixed_costs WHERE is_active = 1 AND valid_to >= ? AND valid_from <= ?",
        (scan_date_from, scan_date_to),
    )
    rows = await cursor.fetchall()

    synced = 0
    skipped = 0

    organize_by = await get_setting(db, "organize_by") or "none"

    for row in rows:
        target_filename = build_fixed_cost_filename(row["supplier_name"])

        # Determine target directory based on organize_by setting
        if organize_by == "supplier":
            target_dir = storage_path / row["supplier_name"]
        elif organize_by == "month":
            # Use valid_from month for organization
            target_dir = storage_path / row["valid_from"][:7]
        else:
            target_dir = storage_path

        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / target_filename

        source_path = Path(row["stored_path"])

        # Check if invoice record already exists in DB
        existing_cursor = await db.execute(
            "SELECT id FROM invoices WHERE source_type = 'fixed_cost' AND source_id = ?",
            (row["id"],),
        )
        if await existing_cursor.fetchone():
            skipped += 1
            continue

        if not source_path.exists():
            logger.warning("Fixed cost %d: source file missing: %s", row["id"], source_path)
            continue

        # Copy to storage if file doesn't exist yet
        if not target_path.exists():
            shutil.copy2(str(source_path), str(target_path))

        # Compute file hash for deduplication
        file_hash = compute_file_hash(target_path)

        # Check hash-based duplicate
        hash_cursor = await db.execute(
            "SELECT id FROM invoices WHERE file_hash = ?", (file_hash,)
        )
        if await hash_cursor.fetchone():
            skipped += 1
            continue

        # Add to invoices table with source_type='fixed_cost'
        await db.execute(
            "INSERT INTO invoices (source_type, source_id, supplier_name, invoice_date, "
            "original_filename, stored_filename, stored_path, file_size_bytes, file_hash, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "fixed_cost",
                row["id"],
                row["supplier_name"],
                row["valid_from"],
                row["original_filename"],
                target_filename,
                str(target_path),
                source_path.stat().st_size,
                file_hash,
                "processed",
            ),
        )
        synced += 1

    await db.commit()

    return FixedCostSyncResponse(
        synced=synced,
        skipped=skipped,
        message=f"{synced} vaste lasten gesynchroniseerd, {skipped} overgeslagen.",
    )


@router.get("/{fc_id}", response_model=FixedCostResponse)
async def get_fixed_cost(
    fc_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> FixedCostResponse:
    """Get a fixed cost by ID."""
    cursor = await db.execute("SELECT * FROM fixed_costs WHERE id = ?", (fc_id,))
    row = await cursor.fetchone()
    if not row:
        raise AppError(
            404,
            "Fixed cost not found",
            "Vaste last niet gevonden.",
            "Controleer het ID.",
        )
    return _row_to_response(row)


@router.put("/{fc_id}", response_model=FixedCostResponse)
async def update_fixed_cost(
    fc_id: int,
    body: FixedCostUpdate,
    db: aiosqlite.Connection = Depends(get_db),
) -> FixedCostResponse:
    """Update fixed cost metadata."""
    cursor = await db.execute("SELECT id FROM fixed_costs WHERE id = ?", (fc_id,))
    if not await cursor.fetchone():
        raise AppError(
            404,
            "Fixed cost not found",
            "Vaste last niet gevonden.",
            "Controleer het ID.",
        )

    updates = []
    params = []
    if body.supplier_name is not None:
        updates.append("supplier_name = ?")
        params.append(body.supplier_name.strip())
    if body.valid_from is not None:
        updates.append("valid_from = ?")
        params.append(body.valid_from)
    if body.valid_to is not None:
        updates.append("valid_to = ?")
        params.append(body.valid_to)
    if body.is_active is not None:
        updates.append("is_active = ?")
        params.append(int(body.is_active))

    if updates:
        updates.append("updated_at = datetime('now')")
        params.append(fc_id)
        await db.execute(
            f"UPDATE fixed_costs SET {', '.join(updates)} WHERE id = ?", params
        )
        await db.commit()

    cursor = await db.execute("SELECT * FROM fixed_costs WHERE id = ?", (fc_id,))
    row = await cursor.fetchone()
    return _row_to_response(row)


@router.delete("/{fc_id}", response_model=MessageResponse)
async def delete_fixed_cost(
    fc_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Delete a fixed cost and its stored file."""
    cursor = await db.execute(
        "SELECT stored_path FROM fixed_costs WHERE id = ?", (fc_id,)
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(
            404,
            "Fixed cost not found",
            "Vaste last niet gevonden.",
            "Controleer het ID.",
        )

    # Delete stored file
    stored = Path(row["stored_path"])
    if stored.exists():
        stored.unlink()

    await db.execute("DELETE FROM fixed_costs WHERE id = ?", (fc_id,))
    await db.commit()
    return MessageResponse(message="Vaste last verwijderd.")


@router.post("/{fc_id}/download")
async def download_fixed_cost(
    fc_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> FileResponse:
    """Download the original PDF for a fixed cost."""
    cursor = await db.execute(
        "SELECT stored_path, original_filename FROM fixed_costs WHERE id = ?",
        (fc_id,),
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(
            404,
            "Fixed cost not found",
            "Vaste last niet gevonden.",
            "Controleer het ID.",
        )

    file_path = Path(row["stored_path"])
    if not file_path.exists():
        raise AppError(
            404,
            "File not found on disk",
            "Het bestand is niet gevonden op de schijf.",
            "Het bestand is mogelijk verwijderd.",
        )

    return FileResponse(
        path=str(file_path),
        filename=row["original_filename"],
        media_type="application/pdf",
    )
