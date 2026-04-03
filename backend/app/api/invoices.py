from pathlib import Path

import aiosqlite
from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from app.database import get_db, get_setting
from app.api.settings import get_excluded_suppliers
from app.dependencies import require_unlocked
from app.exceptions import AppError
from app.schemas.auth import MessageResponse
from app.schemas.invoice import InvoiceListResponse, InvoiceResponse, InvoiceStats, InvoiceSupplierUpdate

router = APIRouter(
    prefix="/api/invoices",
    tags=["invoices"],
    dependencies=[Depends(require_unlocked)],
)

# Column mapping for sort
SORT_COLUMNS = {
    "date": "invoice_date",
    "supplier": "supplier_name",
    "file_size": "file_size_bytes",
    "created_at": "created_at",
}


def _row_to_invoice(row: aiosqlite.Row) -> InvoiceResponse:
    return InvoiceResponse(
        id=row["id"],
        date=row["invoice_date"],
        supplier=row["supplier_name"],
        filename=row["original_filename"] or row["stored_filename"],
        source=row["source_type"],
        source_name=row["email_from"] or row["supplier_name"],
        file_size=row["file_size_bytes"] or 0,
        file_path=row["stored_path"],
        created_at=row["created_at"],
    )


@router.get("/suppliers")
async def list_suppliers(
    db: aiosqlite.Connection = Depends(get_db),
) -> list[str]:
    """Get unique supplier names for filter dropdown."""
    cursor = await db.execute(
        "SELECT DISTINCT supplier_name FROM invoices ORDER BY supplier_name"
    )
    return [row[0] for row in await cursor.fetchall()]


@router.get("/recent")
async def recent_invoices(
    limit: int = Query(10, ge=1, le=50),
    db: aiosqlite.Connection = Depends(get_db),
) -> list[InvoiceResponse]:
    """Get most recently added invoices."""
    excluded = await get_excluded_suppliers(db)
    if excluded:
        placeholders = ", ".join("?" for _ in excluded)
        cursor = await db.execute(
            f"SELECT * FROM invoices WHERE supplier_name NOT IN ({placeholders}) ORDER BY created_at DESC LIMIT ?",
            excluded + [limit],
        )
    else:
        cursor = await db.execute(
            "SELECT * FROM invoices ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
    return [_row_to_invoice(row) for row in await cursor.fetchall()]


@router.get("/stats", response_model=InvoiceStats)
async def invoice_stats(
    db: aiosqlite.Connection = Depends(get_db),
) -> InvoiceStats:
    """Get invoice statistics."""
    excluded = await get_excluded_suppliers(db)
    excl_clause = ""
    excl_params: list = []
    if excluded:
        placeholders = ", ".join("?" for _ in excluded)
        excl_clause = f" WHERE supplier_name NOT IN ({placeholders})"
        excl_params = list(excluded)

    cursor = await db.execute(
        f"SELECT COUNT(*), COALESCE(SUM(file_size_bytes), 0) FROM invoices{excl_clause}",
        excl_params,
    )
    row = await cursor.fetchone()
    total_invoices = row[0]
    total_size = row[1]

    # By supplier
    cursor = await db.execute(
        f"SELECT supplier_name, COUNT(*) FROM invoices{excl_clause} GROUP BY supplier_name ORDER BY COUNT(*) DESC",
        excl_params,
    )
    by_supplier = {r[0]: r[1] for r in await cursor.fetchall()}

    # By month (YYYY-MM)
    cursor = await db.execute(
        f"SELECT substr(invoice_date, 1, 7), COUNT(*) FROM invoices{excl_clause} GROUP BY substr(invoice_date, 1, 7) ORDER BY substr(invoice_date, 1, 7) DESC",
        excl_params,
    )
    by_month = {r[0]: r[1] for r in await cursor.fetchall()}

    # By source
    cursor = await db.execute(
        f"SELECT source_type, COUNT(*) FROM invoices{excl_clause} GROUP BY source_type",
        excl_params,
    )
    by_source = {r[0]: r[1] for r in await cursor.fetchall()}

    return InvoiceStats(
        total_invoices=total_invoices,
        total_size_bytes=total_size,
        by_supplier=by_supplier,
        by_month=by_month,
        by_source=by_source,
    )


@router.get("", response_model=InvoiceListResponse)
async def list_invoices(
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=200),
    supplier: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    source: str | None = None,
    search: str | None = None,
    sort_by: str | None = "date",
    sort_order: str | None = "desc",
    db: aiosqlite.Connection = Depends(get_db),
) -> InvoiceListResponse:
    """List invoices with pagination, filters, search, and sorting."""
    conditions = []
    params: list = []

    excluded = await get_excluded_suppliers(db)
    if excluded:
        placeholders = ", ".join("?" for _ in excluded)
        conditions.append(f"supplier_name NOT IN ({placeholders})")
        params.extend(excluded)

    if supplier:
        conditions.append("supplier_name LIKE ?")
        params.append(f"%{supplier}%")
    if date_from:
        conditions.append("invoice_date >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("invoice_date <= ?")
        params.append(date_to)
    if source:
        conditions.append("source_type = ?")
        params.append(source)
    if search:
        conditions.append(
            "(original_filename LIKE ? OR stored_filename LIKE ? OR supplier_name LIKE ?)"
        )
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    # Count total
    cursor = await db.execute(
        f"SELECT COUNT(*) FROM invoices {where}", params
    )
    total = (await cursor.fetchone())[0]

    # Sorting
    sort_col = SORT_COLUMNS.get(sort_by, "invoice_date")
    order = "ASC" if sort_order == "asc" else "DESC"

    # Fetch page
    offset = (page - 1) * per_page
    cursor = await db.execute(
        f"SELECT * FROM invoices {where} ORDER BY {sort_col} {order} LIMIT ? OFFSET ?",
        params + [per_page, offset],
    )
    rows = await cursor.fetchall()

    return InvoiceListResponse(
        items=[_row_to_invoice(row) for row in rows],
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> InvoiceResponse:
    """Get invoice details."""
    cursor = await db.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
    row = await cursor.fetchone()
    if not row:
        raise AppError(
            404,
            "Invoice not found",
            "Factuur niet gevonden.",
            "Controleer of het factuurnummer correct is.",
        )
    return _row_to_invoice(row)


@router.patch("/{invoice_id}/supplier", response_model=MessageResponse)
async def update_invoice_supplier(
    invoice_id: int,
    body: InvoiceSupplierUpdate,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Update the supplier name for an invoice."""
    cursor = await db.execute("SELECT id FROM invoices WHERE id = ?", (invoice_id,))
    if not await cursor.fetchone():
        raise AppError(
            404,
            "Invoice not found",
            "Factuur niet gevonden.",
            "Controleer of het factuurnummer correct is.",
        )
    await db.execute(
        "UPDATE invoices SET supplier_name = ? WHERE id = ?",
        (body.supplier_name.strip(), invoice_id),
    )
    await db.commit()
    return MessageResponse(message="Leveranciersnaam bijgewerkt.")


@router.get("/{invoice_id}/download")
async def download_invoice(
    invoice_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> FileResponse:
    """Download the invoice PDF file."""
    cursor = await db.execute(
        "SELECT stored_path, stored_filename FROM invoices WHERE id = ?",
        (invoice_id,),
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(
            404,
            "Invoice not found",
            "Factuur niet gevonden.",
            "Controleer of het factuurnummer correct is.",
        )

    # Path traversal protection: ensure file is within configured storage
    storage_path_str = await get_setting(db, "storage_path")
    if storage_path_str:
        storage_base = Path(storage_path_str).resolve()
        file_path = Path(row["stored_path"]).resolve()
        if not str(file_path).startswith(str(storage_base)):
            raise AppError(
                403,
                "Access denied: file outside storage directory",
                "Toegang geweigerd.",
                "Het bestand bevindt zich buiten de opslagmap.",
            )
    else:
        file_path = Path(row["stored_path"]).resolve()

    if not file_path.exists():
        raise AppError(
            404,
            "Invoice file not found on disk",
            "Het factuurbestand is niet gevonden op de schijf.",
            "Het bestand is mogelijk verplaatst of verwijderd.",
        )

    return FileResponse(
        path=str(file_path),
        filename=row["stored_filename"],
        media_type="application/pdf",
    )


@router.delete("/{invoice_id}", response_model=MessageResponse)
async def delete_invoice(
    invoice_id: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> MessageResponse:
    """Delete an invoice (file + database record)."""
    cursor = await db.execute(
        "SELECT stored_path FROM invoices WHERE id = ?", (invoice_id,)
    )
    row = await cursor.fetchone()
    if not row:
        raise AppError(
            404,
            "Invoice not found",
            "Factuur niet gevonden.",
            "Controleer of het factuurnummer correct is.",
        )

    # Delete file from disk (best effort — don't block DB delete if file is unreachable)
    file_path = Path(row["stored_path"]).resolve()
    try:
        if file_path.exists():
            file_path.unlink()
    except OSError:
        pass  # File may have been moved or permissions changed

    # Delete database record
    await db.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
    await db.commit()

    return MessageResponse(message="Factuur verwijderd.")
