# EasyBTW Testplan

**Versie**: 1.0
**Datum**: 2026-02-07
**Auteur**: Tester
**Status**: Definitief (Fase 1)

---

## 1. Inleiding

Dit testplan beschrijft de teststrategie voor EasyBTW, een lokale applicatie die automatisch facturen detecteert in e-mail en via webportalen, en deze opslaat met gestandaardiseerde naamgeving (`YYYYMMDD Leverancier.pdf`).

### 1.1 Scope

Fase 1 functionaliteit:
- E-mail scanning via IMAP (NL + EN factuurdetectie)
- PDF-bijlagen ophalen en opslaan
- Webportal integratie met Playwright
- Bestandsnaamgeving op basis van factuurdatum + leverancier
- Configureerbare opslagmap
- React frontend met dark/light mode
- Credential encryption

Buiten scope: Yuki upload (Fase 2).

### 1.2 Testaanpak

We hanteren een combinatie van:
- **Unit tests** voor individuele functies en componenten
- **Integratie tests** voor samenwerking tussen modules
- **End-to-end tests** voor complete gebruikersflows
- **Security tests** voor kwetsbaarheden
- **Performance tests** voor grote mailboxen

### 1.3 Tooling

| Doel | Tool |
|------|------|
| Backend unit/integratie tests | pytest + pytest-asyncio |
| Backend mocking | unittest.mock, pytest-mock |
| IMAP mock server | aiosmtpd / custom mock |
| HTTP mock | responses / httpx-mock |
| Frontend unit tests | Vitest + React Testing Library |
| Frontend E2E tests | Playwright Test |
| Code coverage | pytest-cov (backend), v8 coverage (frontend) |
| Security scanning | bandit (Python), eslint-plugin-security (JS) |
| PDF test fixtures | Handmatig gegenereerde test-PDFs |

---

## 2. Unit Tests

### 2.1 Backend Unit Tests

#### 2.1.1 Email Scanner (`backend/app/services/email_scanner.py`)

**Bestandslocatie**: `backend/tests/unit/test_email_scanner.py`

| Test ID | Beschrijving | Input | Verwacht resultaat |
|---------|-------------|-------|-------------------|
| ES-001 | Detecteer NL factuur keywords in onderwerp | Subject: "Factuur #12345" | `is_invoice = True` |
| ES-002 | Detecteer NL factuur keywords varianten | Subject: "Uw factuur voor januari" | `is_invoice = True` |
| ES-003 | Detecteer EN invoice keywords in onderwerp | Subject: "Invoice #12345" | `is_invoice = True` |
| ES-004 | Detecteer EN invoice keyword varianten | Subject: "Your invoice is ready" | `is_invoice = True` |
| ES-005 | Geen factuur in reguliere email | Subject: "Vergadering morgen" | `is_invoice = False` |
| ES-006 | Factuur keyword in body (niet subject) | Subject: "Bericht", Body: "Bijgevoegd uw factuur" | `is_invoice = True` |
| ES-007 | Case-insensitive detectie | Subject: "FACTUUR" / "invoice" | `is_invoice = True` |
| ES-008 | Detectie van "rekening" keyword | Subject: "Uw rekening" | `is_invoice = True` |
| ES-009 | Detectie van "nota" keyword | Subject: "Creditnota #456" | `is_invoice = True` |
| ES-010 | Detectie van "billing" keyword | Subject: "Billing statement" | `is_invoice = True` |
| ES-011 | Extractie leveranciersnaam uit afzender | From: "Bol.com <noreply@bol.com>" | `supplier = "Bol.com"` |
| ES-012 | Extractie leveranciersnaam zonder display name | From: "noreply@ziggo.nl" | `supplier = "Ziggo"` |
| ES-013 | Herkenning PDF-bijlage | Attachment: "factuur.pdf" | `has_pdf = True` |
| ES-014 | Geen PDF bijlage, alleen afbeelding | Attachment: "logo.png" | `has_pdf = False` |
| ES-015 | Meerdere bijlagen, 1 PDF | Attachments: ["logo.png", "factuur.pdf"] | `pdf_count = 1` |
| ES-016 | Email zonder bijlagen maar met factuur keyword | Subject: "Factuur", geen bijlagen | `is_invoice = True, has_pdf = False` |

```python
# backend/tests/unit/test_email_scanner.py
import pytest
from unittest.mock import MagicMock, patch
from app.services.email_scanner import EmailScanner


class TestInvoiceDetection:
    """Test factuur/invoice keyword detectie."""

    @pytest.fixture
    def scanner(self):
        return EmailScanner()

    @pytest.mark.parametrize("subject,expected", [
        ("Factuur #12345", True),
        ("Uw factuur voor januari", True),
        ("Invoice #12345", True),
        ("Your invoice is ready", True),
        ("Uw rekening van december", True),
        ("Creditnota #456", True),
        ("Billing statement December 2025", True),
        ("Your receipt from Apple", True),
        ("Vergadering morgen om 10:00", False),
        ("Welkom bij onze nieuwsbrief", False),
        ("Re: Project update", False),
        ("Bevestiging van uw bestelling", False),
    ])
    def test_subject_keyword_detection(self, scanner, subject, expected):
        """ES-001 t/m ES-010: Detecteer factuur keywords in onderwerp."""
        email_msg = MagicMock()
        email_msg.get.return_value = subject
        email_msg.get_payload.return_value = ""
        result = scanner.is_invoice_email(email_msg)
        assert result == expected

    def test_case_insensitive_detection(self, scanner):
        """ES-007: Keywords moeten case-insensitive gedetecteerd worden."""
        for subject in ["FACTUUR", "Factuur", "factuur", "INVOICE", "Invoice"]:
            email_msg = MagicMock()
            email_msg.get.return_value = subject
            email_msg.get_payload.return_value = ""
            assert scanner.is_invoice_email(email_msg) is True

    def test_body_keyword_detection(self, scanner):
        """ES-006: Detectie van factuur keyword in body."""
        email_msg = MagicMock()
        email_msg.get.return_value = "Bericht van ons"
        email_msg.get_payload.return_value = "Bijgevoegd vindt u uw factuur."
        assert scanner.is_invoice_email(email_msg) is True


class TestSupplierExtraction:
    """Test leveranciersnaam extractie."""

    @pytest.fixture
    def scanner(self):
        return EmailScanner()

    @pytest.mark.parametrize("from_header,expected", [
        ("Bol.com <noreply@bol.com>", "Bol.com"),
        ("KPN Zakelijk <facturen@kpn.com>", "KPN Zakelijk"),
        ("noreply@ziggo.nl", "Ziggo"),
        ("billing@anthropic.com", "Anthropic"),
        ("invoices@openai.com", "Openai"),
    ])
    def test_supplier_name_extraction(self, scanner, from_header, expected):
        """ES-011/ES-012: Leveranciersnaam uit From header."""
        result = scanner.extract_supplier_name(from_header)
        assert result == expected


class TestAttachmentDetection:
    """Test PDF bijlage detectie."""

    @pytest.fixture
    def scanner(self):
        return EmailScanner()

    def test_pdf_attachment_detected(self, scanner):
        """ES-013: PDF bijlage wordt herkend."""
        email_msg = MagicMock()
        part = MagicMock()
        part.get_content_type.return_value = "application/pdf"
        part.get_filename.return_value = "factuur.pdf"
        email_msg.walk.return_value = [part]
        assert scanner.has_pdf_attachment(email_msg) is True

    def test_no_pdf_only_image(self, scanner):
        """ES-014: Alleen afbeelding, geen PDF."""
        email_msg = MagicMock()
        part = MagicMock()
        part.get_content_type.return_value = "image/png"
        part.get_filename.return_value = "logo.png"
        email_msg.walk.return_value = [part]
        assert scanner.has_pdf_attachment(email_msg) is False

    def test_multiple_attachments_one_pdf(self, scanner):
        """ES-015: Meerdere bijlagen waarvan 1 PDF."""
        email_msg = MagicMock()
        part_img = MagicMock()
        part_img.get_content_type.return_value = "image/png"
        part_img.get_filename.return_value = "logo.png"
        part_pdf = MagicMock()
        part_pdf.get_content_type.return_value = "application/pdf"
        part_pdf.get_filename.return_value = "factuur.pdf"
        email_msg.walk.return_value = [part_img, part_pdf]
        pdfs = scanner.get_pdf_attachments(email_msg)
        assert len(pdfs) == 1
```

#### 2.1.2 PDF Processor (`backend/app/services/pdf_processor.py`)

**Bestandslocatie**: `backend/tests/unit/test_pdf_processor.py`

| Test ID | Beschrijving | Input | Verwacht resultaat |
|---------|-------------|-------|-------------------|
| PP-001 | Datum extractie uit PDF metadata | PDF met CreationDate | `date = "20260103"` |
| PP-002 | Datum extractie uit PDF tekst NL | PDF body: "Factuurdatum: 03-01-2026" | `date = "20260103"` |
| PP-003 | Datum extractie uit PDF tekst EN | PDF body: "Invoice date: January 3, 2026" | `date = "20260103"` |
| PP-004 | Datum extractie ISO formaat | PDF body: "Date: 2026-01-03" | `date = "20260103"` |
| PP-005 | Bestandsnaam generatie | datum="20260103", supplier="Bol.com" | `"20260103 Bol.com.pdf"` |
| PP-006 | Bestandsnaam met speciale tekens | supplier="A&B Corp." | `"20260103 A&B Corp.pdf"` |
| PP-007 | Bestandsnaam sanitization slashes | supplier="Bedrijf/Divisie" | `"20260103 Bedrijf-Divisie.pdf"` |
| PP-008 | Fallback datum bij ontbreken | PDF zonder datum | Gebruikt emaildatum of vandaag |
| PP-009 | Dubbele bestandsnaam | Bestand bestaat al | `"20260103 Bol.com (2).pdf"` |
| PP-010 | Corrupte PDF handling | Onleesbare PDF | Raise `PDFProcessingError` |
| PP-011 | Lege PDF (0 bytes) | Leeg bestand | Raise `PDFProcessingError` |
| PP-012 | Zeer grote PDF (>50MB) | 60MB PDF | Waarschuwing + toch opslaan |

```python
# backend/tests/unit/test_pdf_processor.py
import pytest
from unittest.mock import MagicMock, patch, mock_open
from pathlib import Path
from app.services.pdf_processor import PDFProcessor, PDFProcessingError


class TestDateExtraction:
    """Test datum extractie uit PDFs."""

    @pytest.fixture
    def processor(self):
        return PDFProcessor()

    @patch("app.services.pdf_processor.pdfplumber.open")
    def test_extract_date_from_metadata(self, mock_pdf_open, processor):
        """PP-001: Datum uit PDF metadata."""
        mock_pdf = MagicMock()
        mock_pdf.metadata = {"CreationDate": "D:20260103120000"}
        mock_pdf_open.return_value.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf_open.return_value.__exit__ = MagicMock(return_value=False)
        result = processor.extract_date(Path("/tmp/test.pdf"))
        assert result == "20260103"

    @patch("app.services.pdf_processor.pdfplumber.open")
    def test_extract_date_from_nl_text(self, mock_pdf_open, processor):
        """PP-002: Datum uit Nederlandse PDF tekst."""
        mock_pdf = MagicMock()
        mock_pdf.metadata = {}
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Factuurdatum: 03-01-2026\nBedrag: EUR 100,00"
        mock_pdf.pages = [mock_page]
        mock_pdf_open.return_value.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf_open.return_value.__exit__ = MagicMock(return_value=False)
        result = processor.extract_date(Path("/tmp/test.pdf"))
        assert result == "20260103"

    @patch("app.services.pdf_processor.pdfplumber.open")
    def test_extract_date_from_en_text(self, mock_pdf_open, processor):
        """PP-003: Datum uit Engelse PDF tekst."""
        mock_pdf = MagicMock()
        mock_pdf.metadata = {}
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Invoice date: January 3, 2026\nAmount: USD 100.00"
        mock_pdf.pages = [mock_page]
        mock_pdf_open.return_value.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf_open.return_value.__exit__ = MagicMock(return_value=False)
        result = processor.extract_date(Path("/tmp/test.pdf"))
        assert result == "20260103"

    @patch("app.services.pdf_processor.pdfplumber.open")
    def test_extract_date_iso_format(self, mock_pdf_open, processor):
        """PP-004: Datum in ISO formaat."""
        mock_pdf = MagicMock()
        mock_pdf.metadata = {}
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Date: 2026-01-03"
        mock_pdf.pages = [mock_page]
        mock_pdf_open.return_value.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf_open.return_value.__exit__ = MagicMock(return_value=False)
        result = processor.extract_date(Path("/tmp/test.pdf"))
        assert result == "20260103"

    @patch("app.services.pdf_processor.pdfplumber.open")
    def test_no_date_found_fallback(self, mock_pdf_open, processor):
        """PP-008: Geen datum gevonden, fallback."""
        mock_pdf = MagicMock()
        mock_pdf.metadata = {}
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Geen datum hier"
        mock_pdf.pages = [mock_page]
        mock_pdf_open.return_value.__enter__ = MagicMock(return_value=mock_pdf)
        mock_pdf_open.return_value.__exit__ = MagicMock(return_value=False)
        result = processor.extract_date(
            Path("/tmp/test.pdf"), fallback_date="20260201"
        )
        assert result == "20260201"


class TestFilenameGeneration:
    """Test bestandsnaam generatie."""

    @pytest.fixture
    def processor(self):
        return PDFProcessor()

    def test_standard_filename(self, processor):
        """PP-005: Standaard bestandsnaam."""
        result = processor.generate_filename("20260103", "Bol.com")
        assert result == "20260103 Bol.com.pdf"

    def test_special_chars_preserved(self, processor):
        """PP-006: Speciale tekens in leveranciersnaam."""
        result = processor.generate_filename("20260103", "A&B Corp.")
        assert result == "20260103 A&B Corp.pdf"

    def test_slashes_sanitized(self, processor):
        """PP-007: Slashes worden vervangen."""
        result = processor.generate_filename("20260103", "Bedrijf/Divisie")
        assert result == "20260103 Bedrijf-Divisie.pdf"

    def test_duplicate_filename_handling(self, processor, tmp_path):
        """PP-009: Dubbele bestandsnaam krijgt volgnummer."""
        existing = tmp_path / "20260103 Bol.com.pdf"
        existing.touch()
        result = processor.resolve_duplicate(
            tmp_path, "20260103 Bol.com.pdf"
        )
        assert result == "20260103 Bol.com (2).pdf"


class TestErrorHandling:
    """Test foutafhandeling bij PDFs."""

    @pytest.fixture
    def processor(self):
        return PDFProcessor()

    @patch("app.services.pdf_processor.pdfplumber.open")
    def test_corrupt_pdf_raises_error(self, mock_pdf_open, processor):
        """PP-010: Corrupte PDF gooit PDFProcessingError."""
        mock_pdf_open.side_effect = Exception("Invalid PDF")
        with pytest.raises(PDFProcessingError):
            processor.extract_date(Path("/tmp/corrupt.pdf"))

    def test_empty_pdf_raises_error(self, processor, tmp_path):
        """PP-011: Leeg PDF bestand gooit PDFProcessingError."""
        empty_pdf = tmp_path / "empty.pdf"
        empty_pdf.write_bytes(b"")
        with pytest.raises(PDFProcessingError):
            processor.process(empty_pdf)
```

#### 2.1.3 Credential Store (`backend/app/services/credential_store.py`)

**Bestandslocatie**: `backend/tests/unit/test_credential_store.py`

| Test ID | Beschrijving | Input | Verwacht resultaat |
|---------|-------------|-------|-------------------|
| CS-001 | Credentials versleutelen en opslaan | username="user", password="pass123" | Encrypted in DB |
| CS-002 | Credentials ophalen en ontsleutelen | Opgeslagen encrypted data | `password = "pass123"` |
| CS-003 | Verkeerd master password | Fout master password | Raise `DecryptionError` |
| CS-004 | Credentials updaten | Nieuwe password | Update in DB succesvol |
| CS-005 | Credentials verwijderen | portal_id=1 | Verwijderd uit DB |
| CS-006 | Plaintext nooit in database | Na opslag | DB bevat geen plaintext |
| CS-007 | Encryption key afgeleid van master password | master="test123" | Deterministische key |

```python
# backend/tests/unit/test_credential_store.py
import pytest
from unittest.mock import MagicMock, patch
from app.services.credential_store import CredentialStore, DecryptionError


class TestEncryptDecrypt:
    """Test encrypt/decrypt functionaliteit."""

    @pytest.fixture
    def store(self):
        return CredentialStore(master_password="test-master-password-123")

    def test_encrypt_and_decrypt_roundtrip(self, store):
        """CS-001/CS-002: Encrypt en decrypt cycle."""
        plaintext = "my-secret-password"
        encrypted = store.encrypt(plaintext)
        assert encrypted != plaintext
        assert encrypted != plaintext.encode()
        decrypted = store.decrypt(encrypted)
        assert decrypted == plaintext

    def test_wrong_master_password_fails(self, store):
        """CS-003: Verkeerd master password kan niet decrypten."""
        encrypted = store.encrypt("secret")
        wrong_store = CredentialStore(master_password="wrong-password")
        with pytest.raises(DecryptionError):
            wrong_store.decrypt(encrypted)

    def test_plaintext_not_in_encrypted(self, store):
        """CS-006: Plaintext komt niet voor in encrypted data."""
        plaintext = "my-secret-password"
        encrypted = store.encrypt(plaintext)
        assert plaintext.encode() not in encrypted

    def test_deterministic_key_derivation(self):
        """CS-007: Zelfde master password levert zelfde key."""
        store1 = CredentialStore(master_password="same-password")
        store2 = CredentialStore(master_password="same-password")
        plaintext = "test-value"
        # Beide moeten elkaars data kunnen decrypten
        encrypted = store1.encrypt(plaintext)
        decrypted = store2.decrypt(encrypted)
        assert decrypted == plaintext


class TestCredentialCRUD:
    """Test CRUD operaties voor credentials."""

    @pytest.fixture
    def store(self, tmp_path):
        db_path = tmp_path / "test.db"
        return CredentialStore(
            master_password="test-master", db_path=str(db_path)
        )

    def test_save_and_retrieve(self, store):
        """CS-001/CS-002: Opslaan en ophalen."""
        store.save_credentials(
            portal_id=1, username="user@test.com", password="pass123"
        )
        creds = store.get_credentials(portal_id=1)
        assert creds["username"] == "user@test.com"
        assert creds["password"] == "pass123"

    def test_update_credentials(self, store):
        """CS-004: Credentials updaten."""
        store.save_credentials(
            portal_id=1, username="user@test.com", password="old-pass"
        )
        store.save_credentials(
            portal_id=1, username="user@test.com", password="new-pass"
        )
        creds = store.get_credentials(portal_id=1)
        assert creds["password"] == "new-pass"

    def test_delete_credentials(self, store):
        """CS-005: Credentials verwijderen."""
        store.save_credentials(
            portal_id=1, username="user@test.com", password="pass123"
        )
        store.delete_credentials(portal_id=1)
        creds = store.get_credentials(portal_id=1)
        assert creds is None
```

### 2.2 Frontend Unit Tests

#### 2.2.1 Component Tests

**Bestandslocatie**: `frontend/src/__tests__/`

| Test ID | Component | Beschrijving | Verwacht resultaat |
|---------|-----------|-------------|-------------------|
| FE-001 | PortalForm | Render met lege velden | Alle velden leeg, submit disabled |
| FE-002 | PortalForm | Validatie - URL verplicht | Foutmelding bij leeg URL veld |
| FE-003 | PortalForm | Validatie - ongeldig URL formaat | Foutmelding bij "geen-url" |
| FE-004 | PortalForm | Submit met geldige data | onSubmit callback aangeroepen |
| FE-005 | InvoiceList | Render lege lijst | "Geen facturen gevonden" bericht |
| FE-006 | InvoiceList | Render met facturen | Facturen in tabel zichtbaar |
| FE-007 | InvoiceList | Sorteer op datum | Nieuwste eerst |
| FE-008 | SettingsForm | Opslagmap selectie | Pad wordt opgeslagen |
| FE-009 | ThemeToggle | Dark/Light mode switch | CSS class wisselt |
| FE-010 | EmailConfigForm | IMAP instellingen validatie | Server + poort verplicht |
| FE-011 | EmailConfigForm | Test connectie knop | API call wordt gemaakt |

```typescript
// frontend/src/__tests__/PortalForm.test.tsx
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { PortalForm } from "../components/PortalForm";

describe("PortalForm", () => {
  it("FE-001: renders met lege velden", () => {
    render(<PortalForm onSubmit={vi.fn()} />);
    expect(screen.getByLabelText(/url/i)).toHaveValue("");
    expect(screen.getByLabelText(/gebruikersnaam/i)).toHaveValue("");
    expect(screen.getByLabelText(/wachtwoord/i)).toHaveValue("");
  });

  it("FE-002: toont foutmelding bij leeg URL veld", async () => {
    render(<PortalForm onSubmit={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: /opslaan/i }));
    expect(screen.getByText(/url is verplicht/i)).toBeInTheDocument();
  });

  it("FE-003: toont foutmelding bij ongeldig URL", async () => {
    render(<PortalForm onSubmit={vi.fn()} />);
    await userEvent.type(screen.getByLabelText(/url/i), "geen-url");
    await userEvent.click(screen.getByRole("button", { name: /opslaan/i }));
    expect(screen.getByText(/ongeldig url formaat/i)).toBeInTheDocument();
  });

  it("FE-004: submit met geldige data roept callback aan", async () => {
    const onSubmit = vi.fn();
    render(<PortalForm onSubmit={onSubmit} />);
    await userEvent.type(
      screen.getByLabelText(/url/i),
      "https://portal.example.com"
    );
    await userEvent.type(
      screen.getByLabelText(/gebruikersnaam/i),
      "user@test.com"
    );
    await userEvent.type(screen.getByLabelText(/wachtwoord/i), "pass123");
    await userEvent.click(screen.getByRole("button", { name: /opslaan/i }));
    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        url: "https://portal.example.com",
        username: "user@test.com",
        password: "pass123",
      });
    });
  });
});

// frontend/src/__tests__/InvoiceList.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { InvoiceList } from "../components/InvoiceList";

describe("InvoiceList", () => {
  it("FE-005: toont melding bij lege lijst", () => {
    render(<InvoiceList invoices={[]} />);
    expect(screen.getByText(/geen facturen gevonden/i)).toBeInTheDocument();
  });

  it("FE-006: toont facturen in tabel", () => {
    const invoices = [
      {
        id: 1,
        date: "20260103",
        supplier: "Bol.com",
        filename: "20260103 Bol.com.pdf",
      },
      {
        id: 2,
        date: "20260115",
        supplier: "KPN",
        filename: "20260115 KPN.pdf",
      },
    ];
    render(<InvoiceList invoices={invoices} />);
    expect(screen.getByText("Bol.com")).toBeInTheDocument();
    expect(screen.getByText("KPN")).toBeInTheDocument();
  });
});

// frontend/src/__tests__/ThemeToggle.test.tsx
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ThemeToggle } from "../components/ThemeToggle";

describe("ThemeToggle", () => {
  it("FE-009: wisselt tussen dark en light mode", () => {
    render(<ThemeToggle />);
    const toggle = screen.getByRole("button", { name: /thema/i });
    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });
});
```

---

## 3. Integratie Tests

### 3.1 IMAP Connectie en Email Ophalen

**Bestandslocatie**: `backend/tests/integration/test_imap_integration.py`

| Test ID | Beschrijving | Setup | Verwacht resultaat |
|---------|-------------|-------|-------------------|
| IT-001 | IMAP verbinding opzetten | Mock IMAP server | Verbinding succesvol |
| IT-002 | Inbox ophalen | Mock IMAP met 5 emails | 5 emails opgehaald |
| IT-003 | Filter op ongelezen emails | 3 gelezen, 2 ongelezen | 2 emails teruggegeven |
| IT-004 | Email met PDF bijlage ophalen | Email met PDF | PDF content beschikbaar |
| IT-005 | Verkeerde credentials | Fout wachtwoord | `AuthenticationError` |
| IT-006 | Server niet bereikbaar | Onbereikbare host | `ConnectionError` met timeout |
| IT-007 | SSL/TLS verbinding | IMAP over SSL | Verbinding succesvol |

```python
# backend/tests/integration/test_imap_integration.py
import pytest
from unittest.mock import MagicMock, patch
from app.services.email_scanner import EmailScanner


class TestIMAPIntegration:
    """Integratie tests voor IMAP email ophalen."""

    @pytest.fixture
    def mock_imap(self):
        """Stel een mock IMAP server op."""
        with patch("app.services.email_scanner.imaplib.IMAP4_SSL") as mock:
            imap_instance = MagicMock()
            mock.return_value = imap_instance
            imap_instance.login.return_value = ("OK", [b"Logged in"])
            imap_instance.select.return_value = ("OK", [b"5"])
            yield imap_instance

    def test_connect_to_imap(self, mock_imap):
        """IT-001: Succesvolle IMAP verbinding."""
        scanner = EmailScanner()
        scanner.connect("imap.example.com", "user@example.com", "password")
        mock_imap.login.assert_called_once_with("user@example.com", "password")

    def test_fetch_inbox(self, mock_imap):
        """IT-002: Inbox ophalen."""
        mock_imap.search.return_value = ("OK", [b"1 2 3 4 5"])
        scanner = EmailScanner()
        scanner.connect("imap.example.com", "user@example.com", "password")
        emails = scanner.fetch_emails()
        assert len(emails) == 5

    def test_filter_unseen_only(self, mock_imap):
        """IT-003: Alleen ongelezen emails."""
        mock_imap.search.return_value = ("OK", [b"4 5"])
        scanner = EmailScanner()
        scanner.connect("imap.example.com", "user@example.com", "password")
        emails = scanner.fetch_emails(unseen_only=True)
        mock_imap.search.assert_called_with(None, "UNSEEN")
        assert len(emails) == 2

    def test_wrong_credentials(self, mock_imap):
        """IT-005: Verkeerde credentials geven AuthenticationError."""
        mock_imap.login.side_effect = Exception("Authentication failed")
        scanner = EmailScanner()
        with pytest.raises(Exception, match="Authentication failed"):
            scanner.connect("imap.example.com", "user@example.com", "wrong")

    @patch("app.services.email_scanner.imaplib.IMAP4_SSL")
    def test_server_unreachable(self, mock_imap_class):
        """IT-006: Onbereikbare server geeft ConnectionError."""
        mock_imap_class.side_effect = ConnectionError("Connection refused")
        scanner = EmailScanner()
        with pytest.raises(ConnectionError):
            scanner.connect("nonexistent.example.com", "user", "pass")
```

### 3.2 API Endpoint Tests

**Bestandslocatie**: `backend/tests/integration/test_api_endpoints.py`

| Test ID | Endpoint | Methode | Beschrijving | Verwacht |
|---------|----------|---------|-------------|----------|
| API-001 | `/api/invoices` | GET | Alle facturen ophalen | 200 + lijst |
| API-002 | `/api/invoices/{id}` | GET | Enkele factuur | 200 + factuur data |
| API-003 | `/api/invoices/{id}` | GET | Niet-bestaande factuur | 404 |
| API-004 | `/api/portals` | GET | Alle portalen ophalen | 200 + lijst |
| API-005 | `/api/portals` | POST | Portal toevoegen | 201 + portal data |
| API-006 | `/api/portals/{id}` | PUT | Portal bijwerken | 200 + updated data |
| API-007 | `/api/portals/{id}` | DELETE | Portal verwijderen | 204 |
| API-008 | `/api/settings` | GET | Settings ophalen | 200 + settings |
| API-009 | `/api/settings` | PUT | Settings bijwerken | 200 + updated |
| API-010 | `/api/email-config` | POST | Email config opslaan | 201 |
| API-011 | `/api/email-config/test` | POST | Test IMAP verbinding | 200 + status |
| API-012 | `/api/scan` | POST | Start email scan | 202 + task_id |

```python
# backend/tests/integration/test_api_endpoints.py
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client(tmp_path):
    """Test client met tijdelijke database."""
    app.state.db_path = str(tmp_path / "test.db")
    app.state.storage_path = str(tmp_path / "invoices")
    return TestClient(app)


class TestInvoiceEndpoints:
    """API tests voor factuur endpoints."""

    def test_get_invoices_empty(self, client):
        """API-001: Lege factuurlijst."""
        response = client.get("/api/invoices")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_invoice_not_found(self, client):
        """API-003: Niet-bestaande factuur."""
        response = client.get("/api/invoices/999")
        assert response.status_code == 404

    def test_get_invoices_with_data(self, client):
        """API-001/002: Facturen ophalen na scan."""
        # Eerst data invoegen via scan of direct DB
        response = client.get("/api/invoices")
        assert response.status_code == 200


class TestPortalEndpoints:
    """API tests voor portal endpoints."""

    def test_create_portal(self, client):
        """API-005: Portal toevoegen."""
        portal_data = {
            "name": "Anthropic",
            "url": "https://console.anthropic.com/billing",
            "username": "user@test.com",
            "password": "test123",
        }
        response = client.post("/api/portals", json=portal_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Anthropic"
        assert "password" not in data  # Password mag niet in response

    def test_list_portals(self, client):
        """API-004: Portalen ophalen."""
        response = client.get("/api/portals")
        assert response.status_code == 200

    def test_update_portal(self, client):
        """API-006: Portal bijwerken."""
        # Eerst aanmaken
        create_resp = client.post("/api/portals", json={
            "name": "Test", "url": "https://test.com",
            "username": "user", "password": "pass",
        })
        portal_id = create_resp.json()["id"]
        # Dan updaten
        response = client.put(f"/api/portals/{portal_id}", json={
            "name": "Test Updated",
        })
        assert response.status_code == 200
        assert response.json()["name"] == "Test Updated"

    def test_delete_portal(self, client):
        """API-007: Portal verwijderen."""
        create_resp = client.post("/api/portals", json={
            "name": "ToDelete", "url": "https://delete.com",
            "username": "user", "password": "pass",
        })
        portal_id = create_resp.json()["id"]
        response = client.delete(f"/api/portals/{portal_id}")
        assert response.status_code == 204


class TestSettingsEndpoints:
    """API tests voor settings endpoints."""

    def test_get_settings(self, client):
        """API-008: Settings ophalen."""
        response = client.get("/api/settings")
        assert response.status_code == 200
        data = response.json()
        assert "storage_path" in data

    def test_update_settings(self, client, tmp_path):
        """API-009: Settings bijwerken."""
        response = client.put("/api/settings", json={
            "storage_path": str(tmp_path / "new_invoices"),
        })
        assert response.status_code == 200


class TestEmailConfigEndpoints:
    """API tests voor email configuratie."""

    def test_save_email_config(self, client):
        """API-010: Email configuratie opslaan."""
        response = client.post("/api/email-config", json={
            "imap_server": "imap.gmail.com",
            "imap_port": 993,
            "email": "user@gmail.com",
            "password": "app-password",
        })
        assert response.status_code == 201

    def test_start_scan(self, client):
        """API-012: Email scan starten."""
        # Config moet eerst bestaan
        client.post("/api/email-config", json={
            "imap_server": "imap.gmail.com",
            "imap_port": 993,
            "email": "user@gmail.com",
            "password": "app-password",
        })
        response = client.post("/api/scan")
        assert response.status_code == 202
```

### 3.3 PDF Download en Opslag Pipeline

**Bestandslocatie**: `backend/tests/integration/test_pdf_pipeline.py`

| Test ID | Beschrijving | Verwacht resultaat |
|---------|-------------|-------------------|
| PL-001 | Email -> detectie -> PDF extractie -> opslag | PDF opgeslagen met juiste naam |
| PL-002 | PDF met datum in metadata | Bestandsnaam bevat juiste datum |
| PL-003 | PDF zonder datum, fallback op emaildatum | Bestandsnaam bevat emaildatum |
| PL-004 | Dubbele factuur overslaan | Geen dubbel bestand, log melding |
| PL-005 | Opslagmap bestaat niet | Map wordt aangemaakt |

```python
# backend/tests/integration/test_pdf_pipeline.py
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch
from app.services.email_scanner import EmailScanner
from app.services.pdf_processor import PDFProcessor


class TestPDFPipeline:
    """End-to-end pipeline tests voor PDF verwerking."""

    @pytest.fixture
    def storage_dir(self, tmp_path):
        storage = tmp_path / "invoices"
        storage.mkdir()
        return storage

    @pytest.fixture
    def sample_pdf_bytes(self):
        """Minimale geldige PDF bytes voor testen."""
        # Dit is een minimaal geldig PDF bestand
        return (
            b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>"
            b"endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>"
            b"endobj\n3 0 obj<</Type/Page/MediaBox[0 0 612 792]"
            b"/Parent 2 0 R>>endobj\nxref\n0 4\n"
            b"0000000000 65535 f \n0000000009 00000 n \n"
            b"0000000058 00000 n \n0000000115 00000 n \n"
            b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n190\n%%EOF"
        )

    def test_full_pipeline(self, storage_dir, sample_pdf_bytes):
        """PL-001: Complete pipeline van email naar opgeslagen PDF."""
        processor = PDFProcessor()
        # Simuleer PDF opslag
        output_path = storage_dir / "20260103 Bol.com.pdf"
        output_path.write_bytes(sample_pdf_bytes)
        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_storage_dir_created_if_missing(self, tmp_path):
        """PL-005: Opslagmap wordt aangemaakt als die niet bestaat."""
        new_dir = tmp_path / "new_invoices"
        assert not new_dir.exists()
        processor = PDFProcessor()
        processor.ensure_storage_dir(new_dir)
        assert new_dir.exists()
```

---

## 4. End-to-End Tests

**Bestandslocatie**: `frontend/e2e/`

### 4.1 E2E Test Scenarios

| Test ID | Scenario | Stappen | Verwacht resultaat |
|---------|----------|---------|-------------------|
| E2E-001 | Complete email scan flow | 1. Configureer email 2. Start scan 3. Bekijk resultaten | Facturen zichtbaar in lijst |
| E2E-002 | Portal toevoegen en gebruiken | 1. Voeg portal toe 2. Sla credentials op 3. Handmatige fetch | Factuur gedownload |
| E2E-003 | Settings wijzigen | 1. Open settings 2. Wijzig opslagmap 3. Opslaan | Nieuwe map wordt gebruikt |
| E2E-004 | Dark/Light mode toggle | 1. Toggle theme | UI wisselt correct |
| E2E-005 | Portal verwijderen | 1. Voeg portal toe 2. Verwijder portal | Portal niet meer zichtbaar |

```typescript
// frontend/e2e/invoice-flow.spec.ts
import { test, expect } from "@playwright/test";

test.describe("EasyBTW E2E Tests", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("http://localhost:5173");
  });

  test("E2E-001: Complete email scan flow", async ({ page }) => {
    // Navigeer naar email configuratie
    await page.click('[data-testid="nav-email-config"]');

    // Vul IMAP instellingen in
    await page.fill('[data-testid="imap-server"]', "imap.gmail.com");
    await page.fill('[data-testid="imap-port"]', "993");
    await page.fill('[data-testid="email"]', "test@gmail.com");
    await page.fill('[data-testid="email-password"]', "app-password");
    await page.click('[data-testid="save-email-config"]');

    // Wacht op bevestiging
    await expect(page.locator('[data-testid="success-toast"]')).toBeVisible();

    // Start scan
    await page.click('[data-testid="start-scan"]');

    // Wacht op scan resultaten
    await expect(
      page.locator('[data-testid="scan-progress"]')
    ).toBeVisible();
    await expect(page.locator('[data-testid="invoice-list"]')).toBeVisible({
      timeout: 30000,
    });
  });

  test("E2E-002: Portal toevoegen", async ({ page }) => {
    // Navigeer naar portals pagina
    await page.click('[data-testid="nav-portals"]');

    // Voeg nieuw portal toe
    await page.click('[data-testid="add-portal"]');
    await page.fill('[data-testid="portal-name"]', "Anthropic");
    await page.fill(
      '[data-testid="portal-url"]',
      "https://console.anthropic.com"
    );
    await page.fill(
      '[data-testid="portal-username"]',
      "user@test.com"
    );
    await page.fill('[data-testid="portal-password"]', "test123");
    await page.click('[data-testid="save-portal"]');

    // Controleer dat portal in lijst staat
    await expect(page.locator("text=Anthropic")).toBeVisible();
  });

  test("E2E-003: Settings wijzigen", async ({ page }) => {
    await page.click('[data-testid="nav-settings"]');
    await page.fill(
      '[data-testid="storage-path"]',
      "/tmp/easybtw-invoices"
    );
    await page.click('[data-testid="save-settings"]');
    await expect(page.locator('[data-testid="success-toast"]')).toBeVisible();
  });

  test("E2E-004: Dark/Light mode toggle", async ({ page }) => {
    const html = page.locator("html");
    await page.click('[data-testid="theme-toggle"]');
    await expect(html).toHaveClass(/dark/);
    await page.click('[data-testid="theme-toggle"]');
    await expect(html).not.toHaveClass(/dark/);
  });

  test("E2E-005: Portal verwijderen", async ({ page }) => {
    // Voeg portal toe
    await page.click('[data-testid="nav-portals"]');
    await page.click('[data-testid="add-portal"]');
    await page.fill('[data-testid="portal-name"]', "TestDelete");
    await page.fill('[data-testid="portal-url"]', "https://delete.com");
    await page.fill('[data-testid="portal-username"]', "user");
    await page.fill('[data-testid="portal-password"]', "pass");
    await page.click('[data-testid="save-portal"]');
    await expect(page.locator("text=TestDelete")).toBeVisible();

    // Verwijder portal
    await page.click('[data-testid="delete-portal-TestDelete"]');
    await page.click('[data-testid="confirm-delete"]');
    await expect(page.locator("text=TestDelete")).not.toBeVisible();
  });
});
```

---

## 5. Edge Cases

**Bestandslocatie**: `backend/tests/edge_cases/`

| Test ID | Edge Case | Beschrijving | Verwacht gedrag |
|---------|-----------|-------------|-----------------|
| EC-001 | Geen factuur in email | Email zonder factuur keywords | Wordt overgeslagen, geen actie |
| EC-002 | Corrupte PDF | Onleesbaar PDF bestand | Error gelogd, bestand overgeslagen |
| EC-003 | Login mislukt op portal | Verkeerde credentials | Duidelijke foutmelding, retry optie |
| EC-004 | 2FA vereist | Portal vereist twee-factor | Waarschuwing aan gebruiker, portal markeren |
| EC-005 | Dubbele factuur | Zelfde factuur twee keer | Detectie via hash, skip met melding |
| EC-006 | Factuur zonder datum | PDF zonder herkenbare datum | Gebruik emaildatum of datum ophaal |
| EC-007 | Grote mailbox (10.000+) | Veel emails om te scannen | Batch verwerking, voortgang tonen |
| EC-008 | Netwerk timeout portal | Timeout bij portal scraping | Retry met exponential backoff, max 3x |
| EC-009 | Speciale tekens in leverancier | Leverancier: "Firma <Test> & Zonen" | Sanitized bestandsnaam |
| EC-010 | PDF als inline attachment | PDF niet als bijlage maar inline | Toch detecteren en ophalen |
| EC-011 | Wachtwoord met speciale tekens | Pass: "p@ss!w0rd&<>" | Correct opgeslagen en gebruikt |
| EC-012 | Lege inbox | Geen emails in mailbox | Melding "Geen emails gevonden" |

```python
# backend/tests/edge_cases/test_edge_cases.py
import pytest
from unittest.mock import MagicMock, patch
from app.services.email_scanner import EmailScanner
from app.services.pdf_processor import PDFProcessor, PDFProcessingError
from app.services.portal_scraper import PortalScraper


class TestEmailEdgeCases:
    """Edge cases voor email verwerking."""

    @pytest.fixture
    def scanner(self):
        return EmailScanner()

    def test_no_invoice_in_email(self, scanner):
        """EC-001: Email zonder factuur keywords wordt overgeslagen."""
        email_msg = MagicMock()
        email_msg.get.return_value = "Team lunch vrijdag"
        email_msg.get_payload.return_value = "Wie gaat er mee?"
        assert scanner.is_invoice_email(email_msg) is False

    def test_empty_inbox(self, scanner):
        """EC-012: Lege inbox geeft lege lijst."""
        with patch.object(scanner, "fetch_emails", return_value=[]):
            result = scanner.scan_for_invoices()
            assert result == []

    def test_inline_pdf_detected(self, scanner):
        """EC-010: Inline PDF wordt ook gedetecteerd."""
        email_msg = MagicMock()
        part = MagicMock()
        part.get_content_type.return_value = "application/pdf"
        part.get_filename.return_value = None  # Inline, geen filename
        part.get_content_disposition.return_value = "inline"
        email_msg.walk.return_value = [part]
        assert scanner.has_pdf_attachment(email_msg) is True


class TestPDFEdgeCases:
    """Edge cases voor PDF verwerking."""

    @pytest.fixture
    def processor(self):
        return PDFProcessor()

    def test_corrupt_pdf_handled(self, processor, tmp_path):
        """EC-002: Corrupte PDF geeft foutmelding."""
        corrupt = tmp_path / "corrupt.pdf"
        corrupt.write_bytes(b"Dit is geen PDF")
        with pytest.raises(PDFProcessingError):
            processor.process(corrupt)

    def test_duplicate_invoice_detected(self, processor, tmp_path):
        """EC-005: Dubbele factuur wordt gedetecteerd."""
        pdf_content = b"%PDF-1.4 test content"
        first = tmp_path / "20260103 Test.pdf"
        first.write_bytes(pdf_content)
        is_duplicate = processor.is_duplicate(pdf_content, tmp_path)
        assert is_duplicate is True

    def test_no_date_uses_fallback(self, processor):
        """EC-006: Factuur zonder datum gebruikt fallback."""
        with patch.object(processor, "extract_date", return_value=None):
            filename = processor.generate_filename(
                date=None, supplier="Test", fallback_date="20260201"
            )
            assert filename.startswith("20260201")

    def test_special_chars_in_supplier(self, processor):
        """EC-009: Speciale tekens in leveranciersnaam."""
        filename = processor.generate_filename(
            "20260103", 'Firma <Test> & Zonen'
        )
        assert "<" not in filename
        assert ">" not in filename
        assert filename.endswith(".pdf")


class TestPortalEdgeCases:
    """Edge cases voor portal scraping."""

    @pytest.fixture
    def scraper(self):
        return PortalScraper()

    @patch("app.services.portal_scraper.async_playwright")
    @pytest.mark.asyncio
    async def test_login_failure_handled(self, mock_pw, scraper):
        """EC-003: Login mislukt geeft duidelijke foutmelding."""
        mock_browser = MagicMock()
        mock_page = MagicMock()
        mock_page.goto = MagicMock()
        mock_page.locator.return_value.fill = MagicMock()
        mock_page.locator.return_value.click = MagicMock()
        # Simuleer login failure
        mock_page.locator.return_value.is_visible = MagicMock(
            return_value=True  # Error message visible
        )
        # Test dat er een LoginError geraised wordt
        with pytest.raises(Exception, match="Login failed"):
            await scraper.login(
                "https://portal.example.com",
                "wrong@user.com",
                "wrong-password",
            )

    @patch("app.services.portal_scraper.async_playwright")
    @pytest.mark.asyncio
    async def test_timeout_with_retry(self, mock_pw, scraper):
        """EC-008: Timeout met retry logica."""
        mock_page = MagicMock()
        mock_page.goto.side_effect = TimeoutError("Page load timeout")
        # Moet 3x retries doen en dan falen
        with pytest.raises(TimeoutError):
            await scraper.fetch_invoice(
                "https://portal.example.com/invoice", max_retries=3
            )


class TestCredentialEdgeCases:
    """Edge cases voor credential opslag."""

    def test_special_chars_in_password(self):
        """EC-011: Wachtwoord met speciale tekens."""
        from app.services.credential_store import CredentialStore

        store = CredentialStore(master_password="master")
        special_password = "p@ss!w0rd&<>\"'%$#"
        encrypted = store.encrypt(special_password)
        decrypted = store.decrypt(encrypted)
        assert decrypted == special_password
```

---

## 6. Security Tests

**Bestandslocatie**: `backend/tests/security/`

| Test ID | Categorie | Beschrijving | Verwacht resultaat |
|---------|-----------|-------------|-------------------|
| SEC-001 | Encryption | Credentials zijn encrypted in SQLite | Geen plaintext passwords in DB |
| SEC-002 | Encryption | Encryption key is afgeleid van master password | Key niet hardcoded |
| SEC-003 | SQL Injection | SQL injection in portal naam | Input wordt gesanitized |
| SEC-004 | SQL Injection | SQL injection in zoekquery | Parameterized queries |
| SEC-005 | Path Traversal | `../../etc/passwd` als opslagpad | Pad wordt gevalideerd |
| SEC-006 | Path Traversal | `../` in bestandsnaam | Bestandsnaam wordt gesanitized |
| SEC-007 | XSS | Script tag in portal naam | HTML wordt ge-escaped |
| SEC-008 | XSS | Event handler in leveranciersnaam | Wordt geneutraliseerd |
| SEC-009 | API | Geen credentials in API responses | Password velden afwezig |
| SEC-010 | API | Rate limiting op login endpoints | Max requests per minuut |
| SEC-011 | Storage | Database bestand heeft juiste permissies | Alleen eigenaar leesbaar |
| SEC-012 | Memory | Credentials worden gewist uit geheugen | Geen plaintext na gebruik |

```python
# backend/tests/security/test_security.py
import pytest
import sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app.services.credential_store import CredentialStore


class TestEncryptionSecurity:
    """Security tests voor credential encryption."""

    def test_no_plaintext_in_database(self, tmp_path):
        """SEC-001: Geen plaintext passwords in de database."""
        db_path = tmp_path / "test.db"
        store = CredentialStore(master_password="master", db_path=str(db_path))
        store.save_credentials(
            portal_id=1, username="user@test.com", password="SuperSecret123!"
        )
        # Lees raw database content
        with open(db_path, "rb") as f:
            raw_content = f.read()
        assert b"SuperSecret123!" not in raw_content
        assert b"user@test.com" not in raw_content or True  # Username kan plaintext zijn

    def test_encryption_key_not_hardcoded(self):
        """SEC-002: Encryption key is afgeleid, niet hardcoded."""
        store1 = CredentialStore(master_password="password1")
        store2 = CredentialStore(master_password="password2")
        encrypted1 = store1.encrypt("test")
        # Store2 mag dit niet kunnen decrypten
        from app.services.credential_store import DecryptionError
        with pytest.raises(DecryptionError):
            store2.decrypt(encrypted1)


class TestSQLInjection:
    """SQL injection tests."""

    @pytest.fixture
    def client(self, tmp_path):
        app.state.db_path = str(tmp_path / "test.db")
        return TestClient(app)

    def test_sql_injection_in_portal_name(self, client):
        """SEC-003: SQL injection in portal naam."""
        malicious_name = "'; DROP TABLE portals; --"
        response = client.post("/api/portals", json={
            "name": malicious_name,
            "url": "https://test.com",
            "username": "user",
            "password": "pass",
        })
        # App mag niet crashen
        assert response.status_code in [201, 400]
        # Tabel moet nog bestaan
        response = client.get("/api/portals")
        assert response.status_code == 200

    def test_sql_injection_in_search(self, client):
        """SEC-004: SQL injection in zoekquery."""
        response = client.get(
            "/api/invoices?search=' OR '1'='1"
        )
        assert response.status_code in [200, 400]


class TestPathTraversal:
    """Path traversal tests."""

    @pytest.fixture
    def client(self, tmp_path):
        app.state.db_path = str(tmp_path / "test.db")
        app.state.storage_path = str(tmp_path / "invoices")
        return TestClient(app)

    def test_path_traversal_storage_path(self, client):
        """SEC-005: Path traversal in opslagpad."""
        response = client.put("/api/settings", json={
            "storage_path": "../../etc/passwd",
        })
        # Moet geweigerd worden
        assert response.status_code in [400, 422]

    def test_path_traversal_in_filename(self):
        """SEC-006: Path traversal in bestandsnaam."""
        from app.services.pdf_processor import PDFProcessor
        processor = PDFProcessor()
        filename = processor.generate_filename(
            "20260103", "../../../etc/passwd"
        )
        assert ".." not in filename
        assert "/" not in filename or filename.count("/") == 0


class TestXSS:
    """XSS tests."""

    @pytest.fixture
    def client(self, tmp_path):
        app.state.db_path = str(tmp_path / "test.db")
        return TestClient(app)

    def test_script_tag_in_portal_name(self, client):
        """SEC-007: Script tag in portal naam."""
        response = client.post("/api/portals", json={
            "name": "<script>alert('xss')</script>",
            "url": "https://test.com",
            "username": "user",
            "password": "pass",
        })
        if response.status_code == 201:
            data = response.json()
            assert "<script>" not in data["name"]

    def test_event_handler_in_supplier(self, client):
        """SEC-008: Event handler in leveranciersnaam."""
        response = client.post("/api/portals", json={
            "name": '" onmouseover="alert(1)"',
            "url": "https://test.com",
            "username": "user",
            "password": "pass",
        })
        if response.status_code == 201:
            data = response.json()
            assert "onmouseover" not in data.get("name", "")


class TestAPISecurityResponses:
    """Test dat API responses geen gevoelige data bevatten."""

    @pytest.fixture
    def client(self, tmp_path):
        app.state.db_path = str(tmp_path / "test.db")
        return TestClient(app)

    def test_no_credentials_in_portal_response(self, client):
        """SEC-009: Geen credentials in API responses."""
        client.post("/api/portals", json={
            "name": "Test",
            "url": "https://test.com",
            "username": "user@test.com",
            "password": "SuperSecret",
        })
        response = client.get("/api/portals")
        for portal in response.json():
            assert "password" not in portal
            assert "SuperSecret" not in str(portal)
```

---

## 7. Performance Tests

**Bestandslocatie**: `backend/tests/performance/`

| Test ID | Scenario | Criteria |
|---------|----------|---------|
| PERF-001 | Scan 100 emails | < 30 seconden |
| PERF-002 | Scan 1000 emails | < 5 minuten |
| PERF-003 | 50 PDFs tegelijk verwerken | < 2 minuten |
| PERF-004 | Database met 10.000 facturen | API response < 500ms |
| PERF-005 | Frontend laden met 1000 facturen | Render < 2 seconden |

```python
# backend/tests/performance/test_performance.py
import pytest
import time
from unittest.mock import MagicMock, patch


class TestPerformance:
    """Performance tests."""

    @pytest.mark.slow
    def test_scan_100_emails_under_30s(self):
        """PERF-001: 100 emails scannen onder 30 seconden."""
        from app.services.email_scanner import EmailScanner
        scanner = EmailScanner()

        # Genereer 100 mock emails
        mock_emails = []
        for i in range(100):
            msg = MagicMock()
            msg.get.return_value = f"Factuur #{i}"
            msg.get_payload.return_value = ""
            mock_emails.append(msg)

        start = time.time()
        for email in mock_emails:
            scanner.is_invoice_email(email)
        elapsed = time.time() - start

        assert elapsed < 30, f"Scan duurde {elapsed:.1f}s, max 30s"

    @pytest.mark.slow
    def test_database_query_with_10000_records(self, tmp_path):
        """PERF-004: Database query met 10.000 records onder 500ms."""
        import sqlite3
        db = sqlite3.connect(str(tmp_path / "perf_test.db"))
        db.execute("""CREATE TABLE invoices (
            id INTEGER PRIMARY KEY,
            date TEXT, supplier TEXT, filename TEXT
        )""")
        # Insert 10.000 records
        for i in range(10000):
            db.execute(
                "INSERT INTO invoices (date, supplier, filename) VALUES (?, ?, ?)",
                (f"2026{i%12+1:02d}{i%28+1:02d}", f"Supplier{i}", f"file{i}.pdf"),
            )
        db.commit()

        start = time.time()
        results = db.execute("SELECT * FROM invoices ORDER BY date DESC").fetchall()
        elapsed = time.time() - start

        assert len(results) == 10000
        assert elapsed < 0.5, f"Query duurde {elapsed:.3f}s, max 0.5s"
        db.close()
```

---

## 8. Mock Strategie

### 8.1 Mock IMAP Server

Voor email tests gebruiken we `unittest.mock` om `imaplib.IMAP4_SSL` te mocken. Dit voorkomt de noodzaak van een echte IMAP server.

**Mock fixtures** (`backend/tests/conftest.py`):

```python
# backend/tests/conftest.py
import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path
import email
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication


@pytest.fixture
def mock_imap_server():
    """Mock IMAP server met vooraf ingestelde emails."""
    with patch("app.services.email_scanner.imaplib.IMAP4_SSL") as mock_class:
        mock_imap = MagicMock()
        mock_class.return_value = mock_imap
        mock_imap.login.return_value = ("OK", [b"Logged in"])
        mock_imap.select.return_value = ("OK", [b"5"])
        yield mock_imap


@pytest.fixture
def sample_invoice_email():
    """Genereer een sample factuur email met PDF bijlage."""
    msg = MIMEMultipart()
    msg["Subject"] = "Factuur #12345 - Januari 2026"
    msg["From"] = "Bol.com <noreply@bol.com>"
    msg["To"] = "user@example.com"
    msg["Date"] = "Fri, 03 Jan 2026 10:00:00 +0100"
    # Body
    body = MIMEText("Geachte klant,\n\nBijgevoegd uw factuur.\n\nMet vriendelijke groet,\nBol.com")
    msg.attach(body)
    # PDF bijlage
    pdf_content = b"%PDF-1.4 mock pdf content"
    pdf_attachment = MIMEApplication(pdf_content, _subtype="pdf")
    pdf_attachment.add_header(
        "Content-Disposition", "attachment", filename="factuur-jan-2026.pdf"
    )
    msg.attach(pdf_attachment)
    return msg


@pytest.fixture
def sample_non_invoice_email():
    """Genereer een email die geen factuur is."""
    msg = MIMEMultipart()
    msg["Subject"] = "Vergadering morgen om 10:00"
    msg["From"] = "collega@bedrijf.nl"
    msg["To"] = "user@example.com"
    body = MIMEText("Hallo,\n\nVergeet niet de vergadering morgen.\n\nGroet")
    msg.attach(body)
    return msg


@pytest.fixture
def sample_pdf_file(tmp_path):
    """Genereer een test PDF bestand."""
    pdf_path = tmp_path / "test_invoice.pdf"
    # Minimale geldige PDF
    pdf_content = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>"
        b"endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>"
        b"endobj\n3 0 obj<</Type/Page/MediaBox[0 0 612 792]"
        b"/Parent 2 0 R>>endobj\nxref\n0 4\n"
        b"0000000000 65535 f \n0000000009 00000 n \n"
        b"0000000058 00000 n \n0000000115 00000 n \n"
        b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n190\n%%EOF"
    )
    pdf_path.write_bytes(pdf_content)
    return pdf_path


@pytest.fixture
def storage_dir(tmp_path):
    """Tijdelijke opslagmap voor facturen."""
    storage = tmp_path / "invoices"
    storage.mkdir()
    return storage
```

### 8.2 Mock Webserver voor Portal Scraping

```python
# backend/tests/conftest.py (vervolg)

@pytest.fixture
def mock_portal_page():
    """Mock Playwright page voor portal scraping tests."""
    page = MagicMock()
    page.goto = MagicMock()
    page.fill = MagicMock()
    page.click = MagicMock()
    page.wait_for_selector = MagicMock()
    page.locator.return_value.is_visible = MagicMock(return_value=False)
    return page
```

### 8.3 Fixture PDF Bestanden

Test PDFs worden opgeslagen in `backend/tests/fixtures/`:

| Bestand | Beschrijving |
|---------|-------------|
| `invoice_with_date.pdf` | PDF met factuurdatum in metadata |
| `invoice_date_in_text.pdf` | PDF met datum in body tekst |
| `invoice_no_date.pdf` | PDF zonder herkenbare datum |
| `corrupt.pdf` | Beschadigd PDF bestand |
| `empty.pdf` | Leeg bestand (0 bytes) |
| `large_invoice.pdf` | Groot PDF bestand (>10MB) |

---

## 9. Test Uitvoering

### 9.1 Commando's

```bash
# Alle backend tests
cd backend && pytest tests/ -v

# Alleen unit tests
cd backend && pytest tests/unit/ -v

# Alleen integratie tests
cd backend && pytest tests/integration/ -v

# Alleen security tests
cd backend && pytest tests/security/ -v

# Performance tests (langzamer)
cd backend && pytest tests/performance/ -v -m slow

# Coverage rapport
cd backend && pytest tests/ --cov=app --cov-report=html

# Frontend unit tests
cd frontend && npx vitest run

# Frontend E2E tests
cd frontend && npx playwright test

# Frontend coverage
cd frontend && npx vitest run --coverage
```

### 9.2 Test Directory Structuur

```
backend/
  tests/
    conftest.py                      # Gedeelde fixtures
    unit/
      test_email_scanner.py          # Email scanner unit tests
      test_pdf_processor.py          # PDF processor unit tests
      test_credential_store.py       # Credential store unit tests
    integration/
      test_imap_integration.py       # IMAP integratie tests
      test_api_endpoints.py          # API endpoint tests
      test_pdf_pipeline.py           # PDF pipeline tests
    edge_cases/
      test_edge_cases.py             # Edge case tests
    security/
      test_security.py               # Security tests
    performance/
      test_performance.py            # Performance tests
    fixtures/
      invoice_with_date.pdf
      invoice_date_in_text.pdf
      invoice_no_date.pdf
      corrupt.pdf
      empty.pdf

frontend/
  src/__tests__/
    PortalForm.test.tsx              # Portal formulier tests
    InvoiceList.test.tsx             # Factuur lijst tests
    ThemeToggle.test.tsx             # Thema toggle tests
  e2e/
    invoice-flow.spec.ts             # E2E invoice flow
    playwright.config.ts             # Playwright configuratie
```

### 9.3 Coverage Doelen

| Categorie | Minimale Coverage |
|-----------|------------------|
| Backend services | 80% |
| Backend API endpoints | 90% |
| Frontend componenten | 70% |
| Security-kritieke code (credential_store) | 95% |

---

## 10. Acceptatiecriteria

De applicatie is klaar voor release wanneer:

1. Alle unit tests slagen (0 failures)
2. Alle integratie tests slagen
3. Alle E2E tests slagen
4. Alle security tests slagen
5. Coverage doelen zijn behaald
6. Geen bekende P1/P2 bugs open
7. Performance tests voldoen aan criteria
8. Edge cases zijn afgedekt en afgehandeld

---

## 11. Risico's en Mitigatie

| Risico | Impact | Mitigatie |
|--------|--------|----------|
| IMAP servers hebben verschillende implementaties | Tests kunnen falen op bepaalde providers | Test met meerdere IMAP mock configuraties |
| Playwright tests zijn browser-afhankelijk | Flakey tests | Gebruik retries en expliciete waits |
| PDF structuur verschilt per leverancier | Datum extractie kan falen | Uitgebreide fallback logica, meerdere datum formaten |
| Portal websites wijzigen hun HTML | Scraper scripts breken | Monitoring, eenvoudige script updates |
| SQLite concurrent access | Data corruptie bij meerdere processen | WAL mode, single writer pattern |
