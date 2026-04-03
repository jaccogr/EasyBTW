"""
Unit tests voor bestandsnaam utilities.

Getest tegen de echte API in:
- app/utils/filename.py: sanitize_supplier_name, build_invoice_filename, resolve_unique_path
"""
from pathlib import Path

import pytest

from app.utils.filename import (
    build_invoice_filename,
    resolve_unique_path,
    sanitize_supplier_name,
)


# ===========================================================================
# 1. BESTANDSNAAM SANITIZATION
# ===========================================================================

class TestSanitizeSupplierName:
    """Tests voor sanitize_supplier_name()."""

    def test_normal_name_unchanged(self):
        """Normale bedrijfsnaam blijft ongewijzigd."""
        assert sanitize_supplier_name("Bol.com") == "Bol.com"

    def test_strips_whitespace(self):
        """Leading/trailing whitespace wordt verwijderd."""
        assert sanitize_supplier_name("  KPN  ") == "KPN"

    def test_removes_invalid_filename_chars(self):
        """Ongeldige bestandsnaam tekens worden verwijderd."""
        assert sanitize_supplier_name('Firma <Test> "Zonen"') == "Firma Test Zonen"

    def test_removes_slashes(self):
        """Forward slashes en backslashes worden verwijderd."""
        assert sanitize_supplier_name("Bedrijf/Divisie") == "BedrijfDivisie"
        assert sanitize_supplier_name("Bedrijf\\Divisie") == "BedrijfDivisie"

    def test_removes_colons(self):
        """Dubbele punt wordt verwijderd."""
        assert sanitize_supplier_name("Company: Division") == "Company Division"

    def test_collapses_multiple_spaces(self):
        """Meerdere spaties worden teruggebracht naar 1."""
        assert sanitize_supplier_name("A   B   C") == "A B C"

    def test_empty_name_becomes_onbekend(self):
        """Lege naam na sanitization wordt 'Onbekend'."""
        assert sanitize_supplier_name("") == "Onbekend"
        assert sanitize_supplier_name("   ") == "Onbekend"

    def test_only_invalid_chars_becomes_onbekend(self):
        """Naam bestaande uit alleen ongeldige tekens wordt 'Onbekend'."""
        assert sanitize_supplier_name('/<>:"\\|?*') == "Onbekend"

    def test_dots_stripped_from_ends(self):
        """Leading/trailing dots worden verwijderd."""
        assert sanitize_supplier_name("...Bedrijf...") == "Bedrijf"

    def test_ampersand_preserved(self):
        """Ampersand (&) wordt behouden."""
        assert sanitize_supplier_name("A&B Corp.") == "A&B Corp"

    def test_parentheses_preserved(self):
        """Haakjes worden behouden."""
        assert sanitize_supplier_name("Bedrijf (NL)") == "Bedrijf (NL)"

    def test_control_chars_removed(self):
        """Control characters (0x00-0x1f) worden verwijderd."""
        assert sanitize_supplier_name("Test\x00Bedrijf") == "TestBedrijf"
        assert sanitize_supplier_name("Tab\there") == "Tabhere"

    def test_pipe_removed(self):
        """Pipe character | wordt verwijderd."""
        assert sanitize_supplier_name("A|B") == "AB"

    def test_question_mark_removed(self):
        """Vraagteken wordt verwijderd."""
        assert sanitize_supplier_name("Test?") == "Test"

    def test_asterisk_removed(self):
        """Asterisk wordt verwijderd."""
        assert sanitize_supplier_name("Test*Corp") == "TestCorp"

    def test_unicode_preserved(self):
        """Unicode tekens (accenten, umlauts) worden behouden."""
        assert sanitize_supplier_name("Cafe\u0301 Zurich\u00fc") == "Cafe\u0301 Zurich\u00fc"

    def test_mixed_valid_invalid(self):
        """Mix van geldige en ongeldige tekens."""
        result = sanitize_supplier_name('Good <Bad> "Name" / Here')
        assert "<" not in result
        assert ">" not in result
        assert '"' not in result
        assert "/" not in result
        assert "Good" in result
        assert "Here" in result

    def test_only_dots_becomes_onbekend(self):
        """Naam van alleen dots wordt 'Onbekend' na strip."""
        assert sanitize_supplier_name("...") == "Onbekend"

    def test_dot_in_middle_preserved(self):
        """Punt midden in naam wordt behouden."""
        assert sanitize_supplier_name("Bol.com B.V.") == "Bol.com B.V"


# ===========================================================================
# 2. BESTANDSNAAM GENERATIE
# ===========================================================================

class TestBuildInvoiceFilename:
    """Tests voor build_invoice_filename()."""

    def test_standard_filename(self):
        """Standaard bestandsnaam: YYYYMMDD Leverancier.pdf."""
        assert build_invoice_filename("2026-01-03", "Bol.com") == "20260103 Bol.com.pdf"

    def test_different_date(self):
        """Andere datum in bestandsnaam."""
        assert build_invoice_filename("2025-12-31", "Anthropic") == "20251231 Anthropic.pdf"

    def test_supplier_with_spaces(self):
        """Leveranciersnaam met spaties."""
        assert build_invoice_filename("2026-01-15", "KPN Zakelijk") == "20260115 KPN Zakelijk.pdf"

    def test_supplier_sanitized(self):
        """Ongeldige tekens in leveranciersnaam worden verwijderd."""
        result = build_invoice_filename("2026-01-03", 'Firma <Test> "Zonen"')
        assert "<" not in result
        assert ">" not in result
        assert '"' not in result
        assert result.endswith(".pdf")
        assert result.startswith("20260103 ")

    def test_empty_supplier_becomes_onbekend(self):
        """Lege leveranciersnaam wordt 'Onbekend'."""
        assert build_invoice_filename("2026-01-03", "") == "20260103 Onbekend.pdf"

    def test_date_dashes_removed(self):
        """Streepjes in datum worden verwijderd."""
        result = build_invoice_filename("2026-06-15", "Test")
        assert result.startswith("20260615")
        assert "-" not in result.split(" ")[0]

    def test_result_ends_with_pdf(self):
        """Resultaat eindigt altijd op .pdf."""
        assert build_invoice_filename("2026-01-01", "Any").endswith(".pdf")

    def test_supplier_with_dots(self):
        """Leverancier met punten in naam (bijv. B.V.)."""
        result = build_invoice_filename("2026-03-15", "TestBedrijf B.V.")
        # Trailing dot gets stripped by sanitize_supplier_name
        assert result == "20260315 TestBedrijf B.V.pdf"


# ===========================================================================
# 3. UNIEKE BESTANDSPADEN
# ===========================================================================

class TestResolveUniquePath:
    """Tests voor resolve_unique_path()."""

    def test_new_file_returns_as_is(self, storage_dir):
        """Bestand dat niet bestaat wordt ongewijzigd teruggegeven."""
        result = resolve_unique_path(storage_dir, "20260103 Bol.com.pdf")
        assert result.name == "20260103 Bol.com.pdf"
        assert result.parent == storage_dir.resolve()

    def test_duplicate_gets_counter(self, storage_dir):
        """Bestaand bestand krijgt (2) suffix."""
        (storage_dir / "20260103 Bol.com.pdf").touch()
        result = resolve_unique_path(storage_dir, "20260103 Bol.com.pdf")
        assert result.name == "20260103 Bol.com (2).pdf"

    def test_multiple_duplicates(self, storage_dir):
        """Meerdere duplicaten krijgen oplopende nummers."""
        (storage_dir / "20260103 Bol.com.pdf").touch()
        (storage_dir / "20260103 Bol.com (2).pdf").touch()
        result = resolve_unique_path(storage_dir, "20260103 Bol.com.pdf")
        assert result.name == "20260103 Bol.com (3).pdf"

    def test_path_traversal_raises_error(self, storage_dir):
        """Path traversal poging gooit ValueError."""
        with pytest.raises(ValueError, match="traversal"):
            resolve_unique_path(storage_dir, "../../etc/passwd")

    def test_resolved_path_is_within_directory(self, storage_dir):
        """Resultaatpad bevindt zich altijd binnen de opgegeven directory."""
        result = resolve_unique_path(storage_dir, "20260103 Test.pdf")
        assert str(result).startswith(str(storage_dir.resolve()))

    def test_three_duplicates(self, storage_dir):
        """Vier bestanden: origineel + (2) + (3) -> volgende is (4)."""
        (storage_dir / "test.pdf").touch()
        (storage_dir / "test (2).pdf").touch()
        (storage_dir / "test (3).pdf").touch()
        result = resolve_unique_path(storage_dir, "test.pdf")
        assert result.name == "test (4).pdf"

    def test_preserves_extension(self, storage_dir):
        """Extensie blijft behouden bij duplicaten."""
        (storage_dir / "document.pdf").touch()
        result = resolve_unique_path(storage_dir, "document.pdf")
        assert result.suffix == ".pdf"

    def test_different_base_names_no_collision(self, storage_dir):
        """Verschillende bestandsnamen botsen niet."""
        (storage_dir / "20260103 Bol.com.pdf").touch()
        result = resolve_unique_path(storage_dir, "20260103 KPN.pdf")
        assert result.name == "20260103 KPN.pdf"

    def test_path_traversal_with_dotdot_in_middle(self, storage_dir):
        """Path traversal met .. midden in pad."""
        with pytest.raises(ValueError, match="traversal"):
            resolve_unique_path(storage_dir, "subdir/../../etc/passwd")

    def test_returns_path_object(self, storage_dir):
        """Retourneert een Path object."""
        result = resolve_unique_path(storage_dir, "test.pdf")
        assert isinstance(result, Path)
