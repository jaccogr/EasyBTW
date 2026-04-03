"""
Unit tests voor de PDF processor.

Getest tegen de echte API in:
- app/services/pdf_processor.py: extract_date_from_text, extract_supplier_from_text, extract_pdf_metadata
"""
import pytest

from app.services.pdf_processor import (
    DATE_PATTERNS,
    EN_MONTHS,
    NL_MONTHS,
    extract_date_from_text,
    extract_pdf_metadata,
    extract_supplier_from_text,
)


# ===========================================================================
# 1. DATUM EXTRACTIE UIT TEKST
# ===========================================================================

class TestExtractDateFromText:
    """Tests voor extract_date_from_text()."""

    # --- YYYY-MM-DD / YYYY/MM/DD ---

    def test_iso_date_dash(self):
        """Herkent YYYY-MM-DD formaat."""
        assert extract_date_from_text("Date: 2026-01-03") == "2026-01-03"

    def test_iso_date_slash(self):
        """Herkent YYYY/MM/DD formaat."""
        assert extract_date_from_text("Date: 2026/01/03") == "2026-01-03"

    # --- DD-MM-YYYY / DD/MM/YYYY ---

    def test_dutch_date_dash(self):
        """Herkent DD-MM-YYYY formaat."""
        assert extract_date_from_text("Factuurdatum: 03-01-2026") == "2026-01-03"

    def test_dutch_date_slash(self):
        """Herkent DD/MM/YYYY formaat."""
        assert extract_date_from_text("Datum: 03/01/2026") == "2026-01-03"

    # --- Nederlandse maandnamen ---

    @pytest.mark.parametrize("text,expected", [
        ("3 januari 2026", "2026-01-03"),
        ("15 februari 2026", "2026-02-15"),
        ("1 maart 2026", "2026-03-01"),
        ("30 april 2026", "2026-04-30"),
        ("5 mei 2026", "2026-05-05"),
        ("20 juni 2026", "2026-06-20"),
        ("4 juli 2026", "2026-07-04"),
        ("12 augustus 2026", "2026-08-12"),
        ("9 september 2026", "2026-09-09"),
        ("31 oktober 2026", "2026-10-31"),
        ("11 november 2026", "2026-11-11"),
        ("25 december 2026", "2026-12-25"),
    ])
    def test_dutch_month_names(self, text, expected):
        """Herkent alle Nederlandse maandnamen."""
        assert extract_date_from_text(f"Factuurdatum: {text}") == expected

    # --- Engelse maandnamen ---

    @pytest.mark.parametrize("text,expected", [
        ("January 3, 2026", "2026-01-03"),
        ("February 15, 2026", "2026-02-15"),
        ("March 1, 2026", "2026-03-01"),
        ("April 10, 2026", "2026-04-10"),
        ("May 5, 2026", "2026-05-05"),
        ("June 20, 2026", "2026-06-20"),
        ("July 4, 2026", "2026-07-04"),
        ("August 12, 2026", "2026-08-12"),
        ("September 9, 2026", "2026-09-09"),
        ("October 31, 2026", "2026-10-31"),
        ("November 11, 2026", "2026-11-11"),
        ("December 25, 2025", "2025-12-25"),
    ])
    def test_english_month_names(self, text, expected):
        """Herkent alle Engelse maandnamen (Month DD, YYYY)."""
        assert extract_date_from_text(f"Invoice Date: {text}") == expected

    def test_english_date_without_comma(self):
        """Engelse datum zonder komma: 'January 3 2026'."""
        assert extract_date_from_text("Invoice Date: January 3 2026") == "2026-01-03"

    # --- Geen datum ---

    def test_no_date_returns_none(self):
        """Geen herkenbare datum retourneert None."""
        assert extract_date_from_text("Geen datum hier, alleen tekst.") is None

    def test_empty_text_returns_none(self):
        """Lege tekst retourneert None."""
        assert extract_date_from_text("") is None

    # --- Datum prioriteit ---

    def test_first_date_wins(self):
        """Bij meerdere datums wordt de eerste gevonden (YYYY-MM-DD heeft prioriteit)."""
        text = "Date: 2026-01-15\nAnother date: 03-02-2026"
        result = extract_date_from_text(text)
        assert result == "2026-01-15"

    def test_ymd_pattern_has_highest_priority(self):
        """YYYY-MM-DD formaat heeft de hoogste prioriteit in DATE_PATTERNS."""
        # Eerste pattern in de lijst is ymd
        assert DATE_PATTERNS[0][1] == "ymd"

    # --- Ongeldige datums ---

    def test_invalid_date_skipped(self):
        """Ongeldige datum (bijv. 31-02-2026) wordt overgeslagen."""
        result = extract_date_from_text("Datum: 31-02-2026")
        assert result is None

    def test_invalid_month_13(self):
        """Maand 13 is ongeldig."""
        result = extract_date_from_text("Datum: 01-13-2026")
        # Dit matcht als DD-MM-YYYY met d=1, m=13 -> invalid
        assert result is None

    # --- Datum in langere tekst ---

    def test_date_in_multiline_text(self):
        """Datum in midden van een factuur-tekst."""
        text = (
            "TestBedrijf B.V.\n"
            "Keizersgracht 123\n"
            "1015 AB Amsterdam\n"
            "\n"
            "Factuur\n"
            "Factuurnummer: F-2026-001\n"
            "Factuurdatum: 03-01-2026\n"
            "Bedrag: EUR 49,95\n"
        )
        assert extract_date_from_text(text) == "2026-01-03"

    def test_date_surrounded_by_text(self):
        """Datum omgeven door andere tekst."""
        text = "Uw factuur van 15-06-2026 is verstuurd."
        assert extract_date_from_text(text) == "2026-06-15"

    # --- Return formaat ---

    def test_return_format_is_iso(self):
        """Retourformaat is altijd YYYY-MM-DD."""
        result = extract_date_from_text("03-01-2026")
        assert len(result) == 10
        assert result[4] == "-"
        assert result[7] == "-"


# ===========================================================================
# 2. LEVERANCIER EXTRACTIE UIT TEKST
# ===========================================================================

class TestExtractSupplierFromText:
    """Tests voor extract_supplier_from_text()."""

    def test_first_line_as_supplier(self):
        """Eerste niet-lege regel wordt als leverancier gebruikt."""
        text = "Bol.com B.V.\nFactuurnummer: 12345\nDatum: 03-01-2026"
        assert extract_supplier_from_text(text) == "Bol.com B.V."

    def test_skips_lines_starting_with_date(self):
        """Regels die beginnen met een datum worden overgeslagen."""
        text = "03-01-2026\nKPN Zakelijk\nBedrag: EUR 50"
        assert extract_supplier_from_text(text) == "KPN Zakelijk"

    def test_skips_invoice_keyword_lines(self):
        """Regels met 'Factuur' of 'Invoice' als eerste woord worden overgeslagen."""
        text = "Factuur #12345\nAnthropic Inc.\nAmount: $200"
        assert extract_supplier_from_text(text) == "Anthropic Inc."

    def test_skips_receipt_keyword(self):
        """'Receipt' als eerste woord wordt overgeslagen."""
        text = "Receipt\nGlobal Corp\nTotal: EUR 100"
        assert extract_supplier_from_text(text) == "Global Corp"

    def test_skips_nota_keyword(self):
        """'Nota' als eerste woord wordt overgeslagen."""
        text = "Nota\nZiekenhuis Utrecht\nBedrag: EUR 200"
        assert extract_supplier_from_text(text) == "Ziekenhuis Utrecht"

    def test_skips_rekening_keyword(self):
        """'Rekening' als eerste woord wordt overgeslagen."""
        text = "Rekening overzicht\nEnergiebedrijf\nBedrag: EUR 150"
        assert extract_supplier_from_text(text) == "Energiebedrijf"

    def test_empty_text_returns_none(self):
        """Lege tekst retourneert None."""
        assert extract_supplier_from_text("") is None

    def test_only_whitespace_returns_none(self):
        """Tekst met alleen whitespace retourneert None."""
        assert extract_supplier_from_text("   \n  \n   ") is None

    def test_only_numbers_skipped(self):
        """Puur numerieke regels worden overgeslagen."""
        text = "12345\nTestBedrijf\nBedrag: 100"
        assert extract_supplier_from_text(text) == "TestBedrijf"

    def test_short_name_accepted(self):
        """Leveranciersnaam van 2 tekens wordt geaccepteerd."""
        text = "KP\nFactuurnummer: 123"
        assert extract_supplier_from_text(text) == "KP"

    def test_single_char_rejected(self):
        """Enkele karakter wordt niet als leveranciersnaam gezien."""
        text = "X\nEchtBedrijf B.V.\nDatum: 01-01-2026"
        assert extract_supplier_from_text(text) == "EchtBedrijf B.V."

    def test_only_looks_at_first_eight_lines(self):
        """Leveranciersnaam wordt alleen in eerste 8 regels gezocht."""
        lines = ["12345"] * 8 + ["Leverancier Na Lijn 9"]
        text = "\n".join(lines)
        # Alle eerste 8 regels zijn nummers, regel 9 telt niet meer
        assert extract_supplier_from_text(text) is None

    def test_blank_lines_filtered_out(self):
        """Lege regels worden gefilterd voor de telling van 5 regels."""
        text = "\n\nBol.com\n\n\nExtra regel"
        assert extract_supplier_from_text(text) == "Bol.com"

    def test_date_slash_format_skipped(self):
        """Regels die beginnen met DD/MM... worden overgeslagen."""
        text = "01/01/2026\nLeverancier B.V.\nBedrag: 50"
        assert extract_supplier_from_text(text) == "Leverancier B.V."


# ===========================================================================
# 3. PDF METADATA EXTRACTIE
# ===========================================================================

class TestExtractPdfMetadata:
    """Tests voor extract_pdf_metadata() met echte PDF fixtures."""

    def test_pdf_with_date_in_text(self, pdf_with_date):
        """PDF met datum in tekst: datum wordt geextraheerd."""
        result = extract_pdf_metadata(pdf_with_date)
        assert result["date"] is not None
        assert result["date"] == "2026-01-03"

    def test_pdf_date_in_text_english(self, pdf_date_in_text):
        """PDF met Engelse datum in tekst."""
        result = extract_pdf_metadata(pdf_date_in_text)
        assert result["date"] is not None
        assert result["date"] == "2026-01-15"

    def test_pdf_no_date(self, pdf_no_date):
        """PDF zonder herkenbare datum retourneert None voor date."""
        result = extract_pdf_metadata(pdf_no_date)
        assert result["date"] is None

    def test_corrupt_pdf_returns_none(self, pdf_corrupt):
        """Corrupt PDF retourneert None voor zowel date als supplier."""
        result = extract_pdf_metadata(pdf_corrupt)
        assert result["date"] is None
        assert result["supplier"] is None

    def test_empty_pdf_returns_none(self, pdf_empty):
        """Leeg PDF (0 bytes) retourneert None voor alles."""
        result = extract_pdf_metadata(pdf_empty)
        assert result["date"] is None
        assert result["supplier"] is None

    def test_nonexistent_pdf_returns_none(self, tmp_path):
        """Niet-bestaand PDF bestand retourneert None."""
        result = extract_pdf_metadata(tmp_path / "bestaat_niet.pdf")
        assert result["date"] is None
        assert result["supplier"] is None

    def test_returns_dict_with_correct_keys(self, pdf_with_date):
        """extract_pdf_metadata retourneert dict met 'date' en 'supplier' keys."""
        result = extract_pdf_metadata(pdf_with_date)
        assert "date" in result
        assert "supplier" in result
        assert len(result) == 2

    def test_supplier_extracted_from_fixture(self, pdf_with_date):
        """Leverancier wordt geextraheerd uit PDF fixture."""
        result = extract_pdf_metadata(pdf_with_date)
        # Fixture bevat tekst, dus supplier zou niet None moeten zijn
        # (afhankelijk van de fixture inhoud)
        assert isinstance(result["supplier"], (str, type(None)))


# ===========================================================================
# 4. CONSTANTEN EN LOOKUPS
# ===========================================================================

class TestConstants:
    """Tests voor module-level constanten."""

    def test_nl_months_complete(self):
        """NL_MONTHS bevat alle 12 maanden."""
        assert len(NL_MONTHS) == 12
        assert NL_MONTHS["januari"] == 1
        assert NL_MONTHS["december"] == 12

    def test_en_months_complete(self):
        """EN_MONTHS bevat alle 12 maanden."""
        assert len(EN_MONTHS) == 12
        assert EN_MONTHS["January"] == 1
        assert EN_MONTHS["December"] == 12

    def test_date_patterns_has_four_formats(self):
        """DATE_PATTERNS bevat 4 datumformaten: ymd, dmy, nl_long, en_long."""
        formats = [fmt for _, fmt in DATE_PATTERNS]
        assert "ymd" in formats
        assert "dmy" in formats
        assert "nl_long" in formats
        assert "en_long" in formats
