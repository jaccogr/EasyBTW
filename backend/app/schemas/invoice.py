from math import ceil

from pydantic import BaseModel, computed_field


class InvoiceResponse(BaseModel):
    """Invoice response matching frontend Invoice type."""
    id: int
    date: str  # invoice_date
    supplier: str  # supplier_name
    filename: str  # original_filename or stored_filename
    source: str  # source_type: 'email' | 'portal'
    source_name: str  # email_from or supplier_name
    file_size: int  # file_size_bytes
    file_path: str  # stored_path
    created_at: str


class InvoiceListResponse(BaseModel):
    """Paginated response matching frontend PaginatedResponse<Invoice>."""
    items: list[InvoiceResponse]
    total: int
    page: int
    per_page: int

    @computed_field
    @property
    def total_pages(self) -> int:
        if self.per_page <= 0:
            return 0
        return ceil(self.total / self.per_page)


class InvoiceSupplierUpdate(BaseModel):
    supplier_name: str


class InvoiceStats(BaseModel):
    total_invoices: int
    total_size_bytes: int
    by_supplier: dict[str, int]
    by_month: dict[str, int]
    by_source: dict[str, int]


class DashboardStats(BaseModel):
    """Dashboard stats matching frontend DashboardStats type."""
    invoices_this_month: int
    invoices_today: int
    active_portals: int
    active_email_accounts: int
    next_scan_at: str | None = None
