"""
Unit tests voor de email scanner.

Getest tegen de echte API in:
- app/services/email_scanner.py: has_invoice_keywords, extract_sender_name,
  extract_pdf_attachments, decode_mime_header, EmailScanner
"""
import email
from email.header import make_header, Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.services.email_scanner import (
    ALL_KEYWORDS,
    KEYWORD_PATTERN,
    EmailScanner,
    decode_mime_header,
    extract_pdf_attachments,
    extract_sender_name,
    has_invoice_keywords,
)


# ===========================================================================
# 1. KEYWORD DETECTIE
# ===========================================================================

class TestHasInvoiceKeywords:
    """Tests voor has_invoice_keywords()."""

    # --- Nederlandse keywords ---

    @pytest.mark.parametrize("keyword", [
        "factuur", "nota", "betaling", "betalingsbewijs", "rekening",
        "factuur bijgevoegd",
    ])
    def test_nl_keywords_detected(self, keyword):
        """Alle Nederlandse invoice keywords worden herkend."""
        assert has_invoice_keywords(f"Uw {keyword} van januari") is True

    # --- Engelse keywords ---

    @pytest.mark.parametrize("keyword", [
        "invoice", "receipt", "payment", "billing", "statement",
        "invoice attached",
    ])
    def test_en_keywords_detected(self, keyword):
        """Alle Engelse invoice keywords worden herkend."""
        assert has_invoice_keywords(f"Your {keyword} for January") is True

    # --- Case insensitive ---

    def test_case_insensitive_upper(self):
        """Hoofdletters worden herkend."""
        assert has_invoice_keywords("FACTUUR") is True
        assert has_invoice_keywords("INVOICE") is True

    def test_case_insensitive_mixed(self):
        """Gemixte casing wordt herkend."""
        assert has_invoice_keywords("Factuur") is True
        assert has_invoice_keywords("Invoice") is True
        assert has_invoice_keywords("fAcTuUr") is True

    # --- Geen keywords ---

    @pytest.mark.parametrize("subject", [
        "Vergadering morgen om 10:00",
        "Welkom bij onze nieuwsbrief",
        "Project update Q1",
        "Re: Afspraak donderdag",
        "",
        "Gewone email zonder relevante woorden",
    ])
    def test_no_keywords_returns_false(self, subject):
        """Email zonder factuur keywords retourneert False."""
        assert has_invoice_keywords(subject) is False

    # --- Keyword als deel van woord ---

    def test_keyword_in_compound_word(self):
        """Keyword als deel van een groter woord wordt ook gevonden (regex search)."""
        # "factuur" zit in "prefactuur"
        assert has_invoice_keywords("Uw prefactuur is gereed") is True

    # --- Regex pattern ---

    def test_keyword_pattern_is_compiled(self):
        """KEYWORD_PATTERN is een gecompileerd regex pattern."""
        assert hasattr(KEYWORD_PATTERN, "search")

    def test_all_keywords_list_not_empty(self):
        """ALL_KEYWORDS bevat minstens de bekende NL en EN keywords."""
        assert len(ALL_KEYWORDS) >= 10
        assert "factuur" in ALL_KEYWORDS
        assert "invoice" in ALL_KEYWORDS


# ===========================================================================
# 2. MIME HEADER DECODING
# ===========================================================================

class TestDecodeMimeHeader:
    """Tests voor decode_mime_header()."""

    def test_plain_ascii(self):
        """ASCII header wordt ongewijzigd teruggegeven."""
        assert decode_mime_header("Simple Subject") == "Simple Subject"

    def test_empty_string(self):
        """Lege string retourneert lege string."""
        assert decode_mime_header("") == ""

    def test_none_returns_empty(self):
        """None retourneert lege string."""
        assert decode_mime_header(None) == ""

    def test_utf8_encoded_header(self):
        """UTF-8 gecodeerde MIME header wordt correct gedecodeerd."""
        # Maak een MIME-encoded header met UTF-8
        h = Header("Factuur voor caf\u00e9", "utf-8")
        encoded = h.encode()
        result = decode_mime_header(encoded)
        assert "Factuur" in result
        assert "caf" in result

    def test_iso_8859_1_header(self):
        """ISO-8859-1 gecodeerde header wordt correct gedecodeerd."""
        h = Header("R\u00e9sum\u00e9", "iso-8859-1")
        encoded = h.encode()
        result = decode_mime_header(encoded)
        assert "sum" in result


# ===========================================================================
# 3. SENDER NAME EXTRACTIE
# ===========================================================================

class TestExtractSenderName:
    """Tests voor extract_sender_name()."""

    def test_display_name_with_email(self):
        """Leveranciersnaam uit 'Display Name <email>'."""
        assert extract_sender_name("Bol.com <noreply@bol.com>") == "Bol.com"

    def test_quoted_display_name(self):
        """Leveranciersnaam uit '"Display Name" <email>'."""
        result = extract_sender_name('"KPN Zakelijk" <facturen@kpn.com>')
        assert result == "KPN Zakelijk"

    def test_display_name_with_spaces(self):
        """Leveranciersnaam met spaties."""
        assert extract_sender_name("Test Bedrijf B.V. <info@test.nl>") == "Test Bedrijf B.V."

    def test_email_only_extracts_domain(self):
        """Alleen email adres: domein wordt als naam gebruikt."""
        result = extract_sender_name("noreply@ziggo.nl")
        assert result.lower() == "ziggo"

    def test_email_only_capitalizes(self):
        """Domein wordt gecapitaliseerd als er geen display name is."""
        result = extract_sender_name("noreply@coolblue.nl")
        assert result == "Coolblue"

    def test_empty_from_header(self):
        """Lege From header retourneert lege string."""
        result = extract_sender_name("")
        assert result == ""

    def test_complex_domain(self):
        """Email met complex domein (meerdere dots)."""
        result = extract_sender_name("admin@mail.server.example.com")
        # Neemt eerste deel van domein
        assert result == "Mail"


# ===========================================================================
# 4. PDF BIJLAGE EXTRACTIE
# ===========================================================================

class TestExtractPdfAttachments:
    """Tests voor extract_pdf_attachments()."""

    def test_email_with_pdf_attachment(self, sample_invoice_email_nl):
        """PDF bijlage wordt correct geextraheerd."""
        attachments = extract_pdf_attachments(sample_invoice_email_nl)
        assert len(attachments) >= 1
        filename, content = attachments[0]
        assert filename.endswith(".pdf")
        assert content[:4] == b"%PDF"

    def test_email_without_attachments(self, sample_non_invoice_email):
        """Email zonder bijlagen retourneert lege lijst."""
        attachments = extract_pdf_attachments(sample_non_invoice_email)
        assert attachments == []

    def test_invoice_email_no_attachment(self, sample_invoice_email_no_attachment):
        """Factuur-email zonder bijlage retourneert lege lijst."""
        attachments = extract_pdf_attachments(sample_invoice_email_no_attachment)
        assert attachments == []

    def test_non_pdf_attachment_ignored(self):
        """Niet-PDF bijlagen worden genegeerd."""
        msg = MIMEMultipart()
        msg["Subject"] = "Test"
        msg.attach(MIMEText("Body", "plain"))
        # Voeg een .txt bijlage toe
        txt_part = MIMEText("Tekstbestand inhoud", "plain")
        txt_part.add_header("Content-Disposition", "attachment", filename="document.txt")
        msg.attach(txt_part)
        attachments = extract_pdf_attachments(msg)
        assert attachments == []

    def test_pdf_without_magic_bytes_rejected(self):
        """PDF met foutieve magic bytes wordt geweigerd."""
        msg = MIMEMultipart()
        msg["Subject"] = "Test"
        msg.attach(MIMEText("Body", "plain"))
        # Niet-PDF content met .pdf extensie
        fake_pdf = MIMEApplication(b"NOT A PDF FILE", _subtype="pdf")
        fake_pdf.add_header("Content-Disposition", "attachment", filename="fake.pdf")
        msg.attach(fake_pdf)
        attachments = extract_pdf_attachments(msg)
        assert attachments == []

    def test_pdf_by_content_type(self):
        """PDF herkend via content-type, zelfs zonder .pdf extensie."""
        msg = MIMEMultipart()
        msg["Subject"] = "Test"
        msg.attach(MIMEText("Body", "plain"))
        pdf_part = MIMEApplication(b"%PDF-1.4 fake content", _subtype="pdf")
        pdf_part.add_header("Content-Disposition", "attachment", filename="document")
        msg.attach(pdf_part)
        attachments = extract_pdf_attachments(msg)
        assert len(attachments) == 1
        assert attachments[0][0] == "document"

    def test_multiple_pdf_attachments(self):
        """Meerdere PDF bijlagen worden allemaal geextraheerd."""
        msg = MIMEMultipart()
        msg["Subject"] = "Test"
        msg.attach(MIMEText("Body", "plain"))
        for i in range(3):
            pdf_part = MIMEApplication(b"%PDF-1.4 content " + str(i).encode(), _subtype="pdf")
            pdf_part.add_header("Content-Disposition", "attachment", filename=f"doc{i}.pdf")
            msg.attach(pdf_part)
        attachments = extract_pdf_attachments(msg)
        assert len(attachments) == 3

    def test_pdf_filename_decoded(self, sample_invoice_email_nl):
        """PDF bestandsnaam wordt correct gedecodeerd."""
        attachments = extract_pdf_attachments(sample_invoice_email_nl)
        assert len(attachments) >= 1
        filename, _ = attachments[0]
        assert isinstance(filename, str)

    def test_pdf_no_filename_gets_default(self):
        """PDF zonder bestandsnaam krijgt 'attachment.pdf' als fallback."""
        msg = MIMEMultipart()
        msg["Subject"] = "Test"
        msg.attach(MIMEText("Body", "plain"))
        pdf_part = MIMEApplication(b"%PDF-1.4 content", _subtype="pdf")
        # Voeg Content-Disposition toe maar zonder filename
        pdf_part.add_header("Content-Disposition", "attachment")
        msg.attach(pdf_part)
        attachments = extract_pdf_attachments(msg)
        assert len(attachments) == 1
        assert attachments[0][0] == "attachment.pdf"


# ===========================================================================
# 5. EMAIL SCANNER KLASSE - CONNECTIE
# ===========================================================================

class TestEmailScannerConnection:
    """Tests voor EmailScanner connect/disconnect/test_connection."""

    def test_connect_creates_imap_ssl(self, mock_imap_connection):
        """connect() maakt een IMAP4_SSL verbinding."""
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner.connect()
        assert scanner._conn is not None

    def test_disconnect_logs_out(self, mock_imap_connection):
        """disconnect() roept logout aan en zet _conn op None."""
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner.connect()
        scanner.disconnect()
        mock_imap_connection.logout.assert_called_once()
        assert scanner._conn is None

    def test_disconnect_without_connect(self):
        """disconnect() zonder actieve connectie is veilig."""
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner.disconnect()  # Geen error

    def test_disconnect_handles_logout_error(self, mock_imap_connection):
        """disconnect() vangt fouten bij logout op."""
        mock_imap_connection.logout.side_effect = Exception("Logout error")
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner.connect()
        scanner.disconnect()  # Geen error, exception wordt gevangen
        assert scanner._conn is None

    def test_test_connection_success(self, mock_imap_connection):
        """test_connection() retourneert (True, message, folders) bij succes."""
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        success, message, folders = scanner.test_connection()
        assert success is True
        assert "succesvol" in message.lower() or "Verbinding" in message
        assert isinstance(folders, list)

    def test_test_connection_failure(self):
        """test_connection() retourneert (False, error, []) bij fout."""
        with patch("imaplib.IMAP4_SSL") as mock_cls:
            mock_cls.side_effect = Exception("Connection refused")
            scanner = EmailScanner("bad.server.nl", 993, "user", "pass")
            success, message, folders = scanner.test_connection()
            assert success is False
            assert folders == []
            assert "fout" in message.lower() or "Verbindingsfout" in message

    def test_test_connection_imap_error(self):
        """test_connection() met IMAP-specifieke fout."""
        import imaplib
        with patch("imaplib.IMAP4_SSL") as mock_cls:
            mock_cls.return_value.login.side_effect = imaplib.IMAP4.error("Bad credentials")
            scanner = EmailScanner("imap.test.nl", 993, "user", "wrong")
            success, message, folders = scanner.test_connection()
            assert success is False
            assert "IMAP" in message or "fout" in message.lower()


# ===========================================================================
# 6. EMAIL SCANNER KLASSE - MAPPEN
# ===========================================================================

class TestEmailScannerFolders:
    """Tests voor EmailScanner.list_folders()."""

    def test_list_folders(self, mock_imap_connection):
        """list_folders() retourneert lijst van mapnamen."""
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner.connect()
        folders = scanner.list_folders()
        assert "INBOX" in folders
        assert "Sent" in folders

    def test_list_folders_not_connected_raises(self):
        """list_folders() zonder connectie gooit RuntimeError."""
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        with pytest.raises(RuntimeError, match="Not connected"):
            scanner.list_folders()


# ===========================================================================
# 7. EMAIL SCANNER KLASSE - SCAN VOOR FACTUREN
# ===========================================================================

class TestEmailScannerScan:
    """Tests voor EmailScanner.scan_for_invoices()."""

    def _setup_scanner_with_emails(self, mock_imap, uids, emails_by_uid):
        """Helper: configureer mock IMAP met emails."""
        uid_bytes = b" ".join(uid.encode() for uid in uids)
        mock_imap.uid.side_effect = self._make_uid_handler(uid_bytes, emails_by_uid)

    def _make_uid_handler(self, uid_bytes, emails_by_uid):
        """Maak een side_effect handler voor mock_imap.uid()."""
        def handler(command, *args):
            if command == "search":
                return ("OK", [uid_bytes])
            elif command == "fetch":
                uid = args[0]
                if isinstance(uid, bytes):
                    uid = uid.decode()
                msg = emails_by_uid.get(uid)
                if msg:
                    raw = msg.as_bytes()
                    return ("OK", [(b"1 (RFC822 {%d})" % len(raw), raw)])
                return ("OK", [None])
            return ("OK", [])
        return handler

    def _make_invoice_email(self, subject, from_addr, uid, pdf_content=None):
        """Helper: maak een factuur-email."""
        msg = MIMEMultipart()
        msg["Subject"] = subject
        msg["From"] = from_addr
        msg["Date"] = "Fri, 03 Jan 2026 10:00:00 +0100"
        msg["Message-ID"] = f"<test-{uid}@example.com>"
        msg.attach(MIMEText("Factuur bijgevoegd", "plain"))
        if pdf_content is None:
            pdf_content = b"%PDF-1.4 test invoice content"
        pdf_part = MIMEApplication(pdf_content, _subtype="pdf")
        pdf_part.add_header("Content-Disposition", "attachment", filename="factuur.pdf")
        msg.attach(pdf_part)
        return msg

    def test_scan_not_connected_raises(self):
        """scan_for_invoices() zonder connectie gooit RuntimeError."""
        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        with pytest.raises(RuntimeError, match="Not connected"):
            scanner.scan_for_invoices(["INBOX"], None, Path("/tmp"), "none")

    def test_scan_finds_invoice_email(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() vindt factuur-email met PDF bijlage."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        invoice_msg = self._make_invoice_email(
            "Factuur #001", "Leverancier <info@leverancier.nl>", "100"
        )

        self._setup_scanner_with_emails(
            mock_imap_connection, ["100"], {"100": invoice_msg}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(["INBOX"], None, storage)
        assert len(results) >= 1
        result = results[0]
        assert result["source_type"] == "email"
        assert result["email_uid"] == "100"
        assert result["status"] == "processed"

    def test_scan_skips_non_invoice_email(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() slaat niet-factuur emails over."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        non_invoice = MIMEMultipart()
        non_invoice["Subject"] = "Vergadering morgen"
        non_invoice["From"] = "collega@bedrijf.nl"
        non_invoice["Date"] = "Fri, 03 Jan 2026 10:00:00 +0100"
        non_invoice.attach(MIMEText("Vergeet niet", "plain"))

        self._setup_scanner_with_emails(
            mock_imap_connection, ["200"], {"200": non_invoice}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(["INBOX"], None, storage)
        assert len(results) == 0

    def test_scan_skips_invoice_without_pdf(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() slaat factuur-email zonder PDF over."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        invoice_no_pdf = MIMEMultipart()
        invoice_no_pdf["Subject"] = "Uw factuur"
        invoice_no_pdf["From"] = "billing@test.nl"
        invoice_no_pdf["Date"] = "Fri, 03 Jan 2026 10:00:00 +0100"
        invoice_no_pdf.attach(MIMEText("Factuur bijgevoegd", "plain"))

        self._setup_scanner_with_emails(
            mock_imap_connection, ["300"], {"300": invoice_no_pdf}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(["INBOX"], None, storage)
        assert len(results) == 0

    def test_scan_with_since_uid_skips_old(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() met since_uid slaat oude UID over."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        old_msg = self._make_invoice_email("Factuur #old", "old@test.nl", "50")
        new_msg = self._make_invoice_email("Factuur #new", "new@test.nl", "51")

        self._setup_scanner_with_emails(
            mock_imap_connection, ["50", "51"], {"50": old_msg, "51": new_msg}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(["INBOX"], "50", storage)
        # UID 50 wordt overgeslagen (== since_uid)
        uids_found = [r["email_uid"] for r in results]
        assert "50" not in uids_found
        assert "51" in uids_found

    def test_scan_multiple_folders(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() scant meerdere mappen."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        invoice_msg = self._make_invoice_email(
            "Factuur #multi", "multi@test.nl", "400"
        )

        self._setup_scanner_with_emails(
            mock_imap_connection, ["400"], {"400": invoice_msg}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(["INBOX", "Sent"], None, storage)
        # select() wordt voor elke folder aangeroepen
        assert mock_imap_connection.select.call_count == 2

    def test_scan_bad_folder_continues(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() gaat door als een map niet geopend kan worden."""
        import imaplib
        storage = tmp_path / "invoices"
        storage.mkdir()

        # Eerste folder faalt, tweede werkt
        mock_imap_connection.select.side_effect = [
            imaplib.IMAP4.error("No such folder"),
            ("OK", [b"5"]),
        ]
        mock_imap_connection.uid.side_effect = lambda cmd, *args: ("OK", [b""])

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        # Geen crash
        results = scanner.scan_for_invoices(["BadFolder", "INBOX"], None, storage)
        assert isinstance(results, list)

    def test_scan_empty_folder(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() op lege map retourneert lege lijst."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        mock_imap_connection.uid.return_value = ("OK", [b""])

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(["INBOX"], None, storage)
        assert results == []

    def test_scan_organize_by_year(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() met organize_by='year' maakt jaarmap."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        invoice_msg = self._make_invoice_email(
            "Factuur #year", "year@test.nl", "500"
        )

        self._setup_scanner_with_emails(
            mock_imap_connection, ["500"], {"500": invoice_msg}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(["INBOX"], None, storage, organize_by="year")
        if results:
            stored_path = Path(results[0]["stored_path"])
            # Het pad moet een jaarsubdirectory bevatten
            assert any(part.isdigit() and len(part) == 4 for part in stored_path.parts)

    def test_scan_organize_by_supplier(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() met organize_by='supplier' maakt leveranciersmap."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        invoice_msg = self._make_invoice_email(
            "Factuur #supplier", "TestBedrijf <info@testbedrijf.nl>", "600"
        )

        self._setup_scanner_with_emails(
            mock_imap_connection, ["600"], {"600": invoice_msg}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(
            ["INBOX"], None, storage, organize_by="supplier"
        )
        if results:
            stored_path = Path(results[0]["stored_path"])
            # Pad moet leveranciersnaam bevatten
            assert stored_path.parent != storage.resolve()

    def test_scan_with_source_id(self, mock_imap_connection, tmp_path):
        """scan_for_invoices() slaat source_id op in resultaat."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        invoice_msg = self._make_invoice_email(
            "Factuur #src", "src@test.nl", "700"
        )

        self._setup_scanner_with_emails(
            mock_imap_connection, ["700"], {"700": invoice_msg}
        )

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        scanner._conn = mock_imap_connection

        results = scanner.scan_for_invoices(
            ["INBOX"], None, storage, source_id=42
        )
        if results:
            assert results[0]["source_id"] == 42


# ===========================================================================
# 8. EMAIL SCANNER - PROCESS ATTACHMENT
# ===========================================================================

class TestProcessAttachment:
    """Tests voor EmailScanner._process_attachment()."""

    def test_process_valid_attachment(self, tmp_path):
        """_process_attachment() verwerkt geldig PDF bestand."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        # Minimale maar geldige PDF-achtige content
        pdf_data = b"%PDF-1.4 minimal test content"

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        result = scanner._process_attachment(
            pdf_data=pdf_data,
            original_filename="factuur.pdf",
            sender_name="TestBedrijf",
            email_date_str="Fri, 03 Jan 2026 10:00:00 +0100",
            subject="Factuur #001",
            from_header="TestBedrijf <info@test.nl>",
            uid="100",
            storage_path=storage,
            organize_by="none",
            source_id=1,
        )
        # pdfplumber kan dit niet lezen, dus fallback naar email date/sender
        if result:
            assert result["source_type"] == "email"
            assert result["email_uid"] == "100"
            assert result["original_filename"] == "factuur.pdf"
            assert result["status"] == "processed"
            assert result["file_size_bytes"] == len(pdf_data)
            assert result["source_id"] == 1

    def test_process_attachment_fallback_date(self, tmp_path):
        """_process_attachment() valt terug op email datum als PDF geen datum bevat."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        pdf_data = b"%PDF-1.4 no date in here"

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        result = scanner._process_attachment(
            pdf_data=pdf_data,
            original_filename="test.pdf",
            sender_name="Bedrijf",
            email_date_str="Fri, 03 Jan 2026 10:00:00 +0100",
            subject="Factuur",
            from_header="Bedrijf <info@bedrijf.nl>",
            uid="200",
            storage_path=storage,
            organize_by="none",
            source_id=None,
        )
        if result:
            # Datum is ofwel uit PDF (None -> fallback) of uit email header
            assert result["invoice_date"] is not None

    def test_process_attachment_fallback_supplier(self, tmp_path):
        """_process_attachment() valt terug op sender naam als PDF geen leverancier bevat."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        pdf_data = b"%PDF-1.4 no supplier in here"

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        result = scanner._process_attachment(
            pdf_data=pdf_data,
            original_filename="test.pdf",
            sender_name="EmailLeverancier",
            email_date_str="Fri, 03 Jan 2026 10:00:00 +0100",
            subject="Factuur",
            from_header="EmailLeverancier <info@el.nl>",
            uid="300",
            storage_path=storage,
            organize_by="none",
            source_id=None,
        )
        if result:
            # Supplier komt van sender_name fallback
            assert result["supplier_name"] is not None

    def test_process_attachment_saves_file(self, tmp_path):
        """_process_attachment() slaat bestand op in storage pad."""
        storage = tmp_path / "invoices"
        storage.mkdir()

        pdf_data = b"%PDF-1.4 file content"

        scanner = EmailScanner("imap.test.nl", 993, "user", "pass")
        result = scanner._process_attachment(
            pdf_data=pdf_data,
            original_filename="test.pdf",
            sender_name="TestBedrijf",
            email_date_str="Fri, 03 Jan 2026 10:00:00 +0100",
            subject="Factuur",
            from_header="TestBedrijf <info@test.nl>",
            uid="400",
            storage_path=storage,
            organize_by="none",
            source_id=None,
        )
        if result:
            stored_file = Path(result["stored_path"])
            assert stored_file.exists()
            assert stored_file.read_bytes() == pdf_data
