import re
from datetime import datetime
from pathlib import Path

import pdfplumber

# Date patterns ordered by specificity
DATE_PATTERNS = [
    # YYYY-MM-DD or YYYY/MM/DD
    (r"(\d{4})[-/](\d{2})[-/](\d{2})", "ymd"),
    # DD-MM-YYYY or DD/MM/YYYY
    (r"(\d{2})[-/](\d{2})[-/](\d{4})", "dmy"),
    # DD month YYYY (Dutch)
    (
        r"(\d{1,2})\s+(januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december)\s+(\d{4})",
        "nl_long",
    ),
    # Month DD, YYYY (English)
    (
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})",
        "en_long",
    ),
]

NL_MONTHS = {
    "januari": 1, "februari": 2, "maart": 3, "april": 4,
    "mei": 5, "juni": 6, "juli": 7, "augustus": 8,
    "september": 9, "oktober": 10, "november": 11, "december": 12,
}

EN_MONTHS = {
    "January": 1, "February": 2, "March": 3, "April": 4,
    "May": 5, "June": 6, "July": 7, "August": 8,
    "September": 9, "October": 10, "November": 11, "December": 12,
}


def extract_date_from_text(text: str) -> str | None:
    """Extract invoice date from PDF text. Returns YYYY-MM-DD or None."""
    for pattern, fmt in DATE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            continue
        try:
            if fmt == "ymd":
                y, m, d = int(match.group(1)), int(match.group(2)), int(match.group(3))
            elif fmt == "dmy":
                d, m, y = int(match.group(1)), int(match.group(2)), int(match.group(3))
            elif fmt == "nl_long":
                d = int(match.group(1))
                m = NL_MONTHS.get(match.group(2).lower())
                y = int(match.group(3))
                if m is None:
                    continue
            elif fmt == "en_long":
                m = EN_MONTHS.get(match.group(1))
                d = int(match.group(2))
                y = int(match.group(3))
                if m is None:
                    continue
            else:
                continue
            # Validate date
            dt = datetime(y, m, d)
            return dt.strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            continue
    return None


_DATE_WORDS = re.compile(
    r"\b(date|datum|issue\s*date|factuurdatum|vervaldatum|due\s*date|"
    r"january|february|march|april|may|june|july|august|september|october|november|december|"
    r"januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december)\b",
    re.IGNORECASE,
)
_INVOICE_WORDS = re.compile(
    r"\b(invoice|factuur|rekening|receipt|nota|tax\s*document|btw|vat|"
    r"belasting|credit\s*note|creditnota|payment|betaling|betalingsbewijs)\b",
    re.IGNORECASE,
)
_POSTCODE_NL = re.compile(r"\d{4}\s*[A-Z]{2}")
_LONG_DIGIT_SEQ = re.compile(r"\d{6,}")


def extract_supplier_from_text(text: str) -> str | None:
    """Try to extract supplier name from PDF text.

    Heuristic: use the first non-empty line that looks like a company name.
    """
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    for line in lines[:8]:
        # Skip lines that look like date-prefixed numbers (e.g. 2026-01-15)
        if re.match(r"^\d+[-/]", line):
            continue
        # Skip lines longer than 60 chars — likely descriptions, not names
        if len(line) > 60:
            continue
        # Skip lines containing date-related words anywhere
        if _DATE_WORDS.search(line):
            continue
        # Skip lines containing invoice/tax keywords anywhere
        if _INVOICE_WORDS.search(line):
            continue
        # Skip lines with Dutch postcodes (address lines)
        if _POSTCODE_NL.search(line):
            continue
        # Skip lines with long digit sequences (invoice/account numbers)
        if _LONG_DIGIT_SEQ.search(line):
            continue
        # Skip purely numeric lines
        if line.replace(" ", "").replace("-", "").replace(".", "").isdigit():
            continue
        # A company name: at least 2 characters
        if len(line) >= 2:
            return line
    return None


def extract_pdf_metadata(pdf_path: Path) -> dict:
    """Extract date and supplier from a PDF file.

    Returns dict with keys: date (YYYY-MM-DD or None), supplier (str or None)
    """
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages[:2]:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception:
        return {"date": None, "supplier": None}

    return {
        "date": extract_date_from_text(text),
        "supplier": extract_supplier_from_text(text),
    }
