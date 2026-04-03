from pydantic import BaseModel


class FixedCostCreate(BaseModel):
    supplier_name: str
    valid_from: str
    valid_to: str


class FixedCostUpdate(BaseModel):
    supplier_name: str | None = None
    valid_from: str | None = None
    valid_to: str | None = None
    is_active: bool | None = None


class FixedCostResponse(BaseModel):
    id: int
    supplier_name: str
    original_filename: str
    stored_path: str
    valid_from: str
    valid_to: str
    is_active: bool
    created_at: str
    updated_at: str


class FixedCostSyncResponse(BaseModel):
    synced: int
    skipped: int
    message: str
