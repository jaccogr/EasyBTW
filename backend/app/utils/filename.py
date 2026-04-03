import re
from pathlib import Path

# Characters not allowed in filenames
INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_supplier_name(name: str) -> str:
    """Sanitize supplier name for use in filenames."""
    name = name.strip()
    name = INVALID_CHARS.sub("", name)
    # Collapse multiple spaces
    name = re.sub(r"\s+", " ", name)
    # Remove leading/trailing dots and spaces
    name = name.strip(". ")
    if not name:
        name = "Onbekend"
    return name


def build_invoice_filename(date_str: str, supplier: str) -> str:
    """Build filename in format YYYYMMDD Leverancier.pdf.

    Args:
        date_str: Date in YYYY-MM-DD format
        supplier: Supplier name

    Returns:
        Filename like "20260103 Bol.com.pdf"
    """
    date_part = date_str.replace("-", "")
    supplier_clean = sanitize_supplier_name(supplier)
    return f"{date_part} {supplier_clean}.pdf"


def build_fixed_cost_filename(supplier: str) -> str:
    """Build filename for fixed cost: Leverancier.pdf (without date).

    Args:
        supplier: Supplier name

    Returns:
        Filename like "Bol.com.pdf"
    """
    supplier_clean = sanitize_supplier_name(supplier)
    return f"{supplier_clean}.pdf"


def resolve_unique_path(directory: Path, filename: str) -> Path:
    """Resolve a unique file path, adding (2), (3), etc. for duplicates.

    Also performs path traversal check via realpath.
    """
    target = (directory / filename).resolve()
    # Path traversal check
    if not str(target).startswith(str(directory.resolve())):
        raise ValueError("Path traversal detected")

    if not target.exists():
        return target

    stem = target.stem
    suffix = target.suffix
    counter = 2
    while True:
        candidate = directory / f"{stem} ({counter}){suffix}"
        candidate = candidate.resolve()
        if not candidate.exists():
            return candidate
        counter += 1
