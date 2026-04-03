"""
Gedeelde test fixtures voor EasyBTW backend tests.

Bevat:
- CredentialStore fixtures (setup + unlocked)
- Mock IMAP server fixtures
- Sample email berichten (NL factuur, EN invoice, niet-factuur)
- Test PDF bestandspaden
- Tijdelijke opslag directories
- SQLite database fixtures (sync, voor unit tests)
- Playwright mock fixtures
"""
import sqlite3
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Pad naar fixture bestanden
FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# Opslag & data directories
# ---------------------------------------------------------------------------

@pytest.fixture
def storage_dir(tmp_path):
    """Tijdelijke opslagmap voor facturen."""
    storage = tmp_path / "invoices"
    storage.mkdir()
    return storage


@pytest.fixture
def data_dir(tmp_path):
    """Tijdelijke data directory (database, config)."""
    data = tmp_path / "data"
    data.mkdir()
    return data


# ---------------------------------------------------------------------------
# Database fixtures (sync sqlite3 voor unit tests)
# ---------------------------------------------------------------------------

@pytest.fixture
def db_path(data_dir):
    """Pad naar tijdelijke test database."""
    return str(data_dir / "test.db")


@pytest.fixture
def db_connection(db_path):
    """SQLite database connectie met volledig EasyBTW schema."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS email_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            imap_server TEXT NOT NULL,
            imap_port INTEGER NOT NULL DEFAULT 993,
            username TEXT NOT NULL,
            password_encrypted TEXT NOT NULL,
            folders TEXT NOT NULL DEFAULT 'INBOX',
            is_active INTEGER NOT NULL DEFAULT 1,
            last_scan_at TEXT, last_scan_uid TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS portals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            login_url TEXT NOT NULL,
            username_encrypted TEXT NOT NULL,
            password_encrypted TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            last_scrape_at TEXT, last_scrape_status TEXT,
            scrape_interval_days INTEGER DEFAULT 30,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_type TEXT NOT NULL, source_id INTEGER,
            supplier_name TEXT NOT NULL, invoice_date TEXT NOT NULL,
            original_filename TEXT, stored_filename TEXT NOT NULL,
            stored_path TEXT NOT NULL, file_size_bytes INTEGER,
            email_subject TEXT, email_from TEXT, email_uid TEXT,
            status TEXT NOT NULL DEFAULT 'processed', error_message TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# CredentialStore fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def credential_store():
    """Verse CredentialStore instance (niet ge-setup, niet ontgrendeld)."""
    from app.services.credential_store import CredentialStore
    return CredentialStore()


@pytest.fixture
def setup_store():
    """CredentialStore na setup. Retourneert (store, salt_b64, verify_encrypted).

    De store is na setup automatisch ontgrendeld.
    """
    from app.services.credential_store import CredentialStore
    store = CredentialStore()
    salt_b64, verify_encrypted = store.setup("test-master-2026!")
    return store, salt_b64, verify_encrypted


@pytest.fixture
def unlocked_store(setup_store):
    """CredentialStore die al is ontgrendeld. Retourneert (store, salt_b64, verify)."""
    return setup_store


# ---------------------------------------------------------------------------
# IMAP mock fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_imap_connection():
    """Mock imaplib.IMAP4_SSL."""
    with patch("imaplib.IMAP4_SSL") as mock_class:
        mock_imap = MagicMock()
        mock_class.return_value = mock_imap
        mock_imap.login.return_value = ("OK", [b"Logged in"])
        mock_imap.select.return_value = ("OK", [b"5"])
        mock_imap.logout.return_value = ("BYE", [b"Logging out"])
        mock_imap.list.return_value = ("OK", [
            b'(\\HasNoChildren) "/" "INBOX"',
            b'(\\HasNoChildren) "/" "Sent"',
        ])
        yield mock_imap


# ---------------------------------------------------------------------------
# Email fixtures
# ---------------------------------------------------------------------------

def _build_email(subject, from_addr, to_addr, date, msg_id, body_text,
                 pdf_content=None, pdf_filename=None):
    """Helper om een MIME email op te bouwen."""
    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg["Date"] = date
    msg["Message-ID"] = msg_id
    msg.attach(MIMEText(body_text, "plain", "utf-8"))
    if pdf_content and pdf_filename:
        pdf_part = MIMEApplication(pdf_content, _subtype="pdf")
        pdf_part.add_header("Content-Disposition", "attachment", filename=pdf_filename)
        msg.attach(pdf_part)
    return msg


@pytest.fixture
def sample_invoice_email_nl():
    """Nederlandse factuur-email met PDF bijlage."""
    pdf_content = (FIXTURES_DIR / "invoice_with_date.pdf").read_bytes()
    return _build_email(
        subject="Factuur #12345 - Januari 2026",
        from_addr="Bol.com <noreply@bol.com>",
        to_addr="user@example.com",
        date="Fri, 03 Jan 2026 10:00:00 +0100",
        msg_id="<factuur-nl-001@bol.com>",
        body_text="Geachte klant,\n\nBijgevoegd uw factuur.\n\nMvg,\nBol.com",
        pdf_content=pdf_content,
        pdf_filename="factuur-jan-2026.pdf",
    )


@pytest.fixture
def sample_invoice_email_en():
    """Engelse invoice-email met PDF bijlage."""
    pdf_content = (FIXTURES_DIR / "invoice_date_in_text.pdf").read_bytes()
    return _build_email(
        subject="Your Invoice from Anthropic - December 2025",
        from_addr="Anthropic <billing@anthropic.com>",
        to_addr="user@example.com",
        date="Tue, 31 Dec 2025 09:00:00 -0800",
        msg_id="<invoice-en-001@anthropic.com>",
        body_text="Please find attached your invoice for December 2025.",
        pdf_content=pdf_content,
        pdf_filename="invoice-dec-2025.pdf",
    )


@pytest.fixture
def sample_non_invoice_email():
    """Reguliere email die geen factuur is."""
    return _build_email(
        subject="Vergadering morgen om 10:00",
        from_addr="Jan Jansen <jan@bedrijf.nl>",
        to_addr="user@example.com",
        date="Thu, 02 Jan 2026 15:30:00 +0100",
        msg_id="<meeting-001@bedrijf.nl>",
        body_text="Vergeet niet de vergadering morgen om 10:00.",
    )


@pytest.fixture
def sample_invoice_email_no_attachment():
    """Factuur-email zonder PDF bijlage."""
    return _build_email(
        subject="Uw factuur staat klaar",
        from_addr="KPN <noreply@kpn.com>",
        to_addr="user@example.com",
        date="Mon, 06 Jan 2026 08:00:00 +0100",
        msg_id="<factuur-noattach-001@kpn.com>",
        body_text="Uw factuur is beschikbaar. Log in op MijnKPN.",
    )


# ---------------------------------------------------------------------------
# PDF fixture paden
# ---------------------------------------------------------------------------

@pytest.fixture
def pdf_with_date():
    """Test PDF met factuurdatum in metadata en tekst."""
    return FIXTURES_DIR / "invoice_with_date.pdf"


@pytest.fixture
def pdf_date_in_text():
    """Test PDF met datum alleen in body tekst."""
    return FIXTURES_DIR / "invoice_date_in_text.pdf"


@pytest.fixture
def pdf_no_date():
    """Test PDF zonder herkenbare datum."""
    return FIXTURES_DIR / "invoice_no_date.pdf"


@pytest.fixture
def pdf_corrupt():
    """Corrupt/ongeldig PDF bestand."""
    return FIXTURES_DIR / "corrupt.pdf"


@pytest.fixture
def pdf_empty():
    """Leeg PDF bestand (0 bytes)."""
    return FIXTURES_DIR / "empty.pdf"


# ---------------------------------------------------------------------------
# Playwright mock fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_playwright_page():
    """Mock Playwright page object voor portal scraping tests."""
    page = MagicMock()
    page.goto = MagicMock()
    page.fill = MagicMock()
    page.click = MagicMock()
    page.wait_for_selector = MagicMock()
    page.wait_for_timeout = MagicMock()
    page.locator.return_value.is_visible = MagicMock(return_value=False)
    page.locator.return_value.fill = MagicMock()
    page.locator.return_value.click = MagicMock()
    page.close = MagicMock()
    return page
