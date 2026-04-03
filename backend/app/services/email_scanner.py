import email
import imaplib
import logging
import re
import tempfile
import urllib.request
import urllib.error
from datetime import datetime
from email.header import decode_header
from pathlib import Path

from app.services.pdf_processor import extract_pdf_metadata
from app.utils.file_hash import compute_file_hash
from app.utils.filename import build_invoice_filename, resolve_unique_path

logger = logging.getLogger(__name__)

# Invoice detection keywords
INVOICE_KEYWORDS_NL = [
    "factuur", "nota", "betaling", "betalingsbewijs", "rekening",
    "factuur bijgevoegd", "ordernummer", "orderbevestiging",
    "bestelling", "aankoopbewijs",
]
INVOICE_KEYWORDS_EN = [
    "invoice", "receipt", "payment", "billing", "statement",
    "invoice attached",
]
ALL_KEYWORDS = INVOICE_KEYWORDS_NL + INVOICE_KEYWORDS_EN
KEYWORD_PATTERN = re.compile(
    "|".join(re.escape(kw) for kw in ALL_KEYWORDS), re.IGNORECASE
)

# URL patterns that likely point to downloadable invoices/receipts
INVOICE_URL_PATTERNS = re.compile(
    r'https?://[^\s<>"\']+(?:invoice|receipt|billing|factuur|pdf|download)[^\s<>"\']*',
    re.IGNORECASE,
)

# Domains known to host invoices (Stripe, PayPal, etc.)
INVOICE_DOMAINS = [
    "invoice.stripe.com",
    "pay.stripe.com",
    "receipt.stripe.com",
    "billing.stripe.com",
]


def decode_mime_header(header_value: str) -> str:
    """Decode a MIME-encoded email header."""
    if not header_value:
        return ""
    parts = decode_header(header_value)
    decoded = []
    for part, charset in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(part)
    return " ".join(decoded)


def extract_sender_name(from_header: str) -> str:
    """Extract readable sender name from From header."""
    decoded = decode_mime_header(from_header)
    match = re.match(r'^"?([^"<]+)"?\s*<', decoded)
    if match:
        return match.group(1).strip()
    match = re.search(r"@([\w.-]+)", decoded)
    if match:
        domain = match.group(1)
        name = domain.split(".")[0]
        return name.capitalize()
    return decoded.strip()


def has_invoice_keywords(subject: str) -> bool:
    """Check if subject contains invoice-related keywords."""
    return KEYWORD_PATTERN.search(subject) is not None


def extract_pdf_attachments(msg: email.message.Message) -> list[tuple[str, bytes]]:
    """Extract PDF attachments from email. Returns list of (filename, content)."""
    attachments = []
    for part in msg.walk():
        content_type = part.get_content_type()
        content_disposition = str(part.get("Content-Disposition", ""))
        if "attachment" not in content_disposition and content_type != "application/pdf":
            continue
        filename = part.get_filename()
        if filename:
            filename = decode_mime_header(filename)
        if content_type == "application/pdf" or (
            filename and filename.lower().endswith(".pdf")
        ):
            payload = part.get_payload(decode=True)
            if payload:
                if payload[:4] == b"%PDF":
                    attachments.append((filename or "attachment.pdf", payload))
    return attachments


def _get_email_body(msg: email.message.Message) -> str:
    """Extract email body text (HTML preferred, plain text fallback)."""
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            ct = part.get_content_type()
            if ct == "text/html":
                p = part.get_payload(decode=True)
                if p:
                    body = p.decode("utf-8", errors="replace")
                    break
            elif ct == "text/plain" and not body:
                p = part.get_payload(decode=True)
                if p:
                    body = p.decode("utf-8", errors="replace")
    else:
        p = msg.get_payload(decode=True)
        if p:
            body = p.decode("utf-8", errors="replace")
    return body


def extract_invoice_urls(body: str) -> list[str]:
    """Extract URLs from email body that likely point to invoices/receipts."""
    if not body:
        return []

    # Find all URLs in the body
    all_urls = re.findall(r'https?://[^\s<>"\')\]]+', body)

    # Filter out static assets
    asset_ext = re.compile(
        r'\.(png|jpg|jpeg|gif|svg|ico|css|js|woff2?|ttf|eot|bmp|webp)(\?|$)',
        re.IGNORECASE,
    )
    # Filter out tracking/unsubscribe/social links
    skip_patterns = re.compile(
        r'(unsubscribe|tracking|click\.|list-manage|mailchimp|facebook\.com|twitter\.com|'
        r'linkedin\.com|instagram\.com|youtube\.com|google\.com/maps|mailto:)',
        re.IGNORECASE,
    )

    invoice_urls = []
    for url in all_urls:
        if asset_ext.search(url):
            continue
        if skip_patterns.search(url):
            continue

        # Check if URL matches invoice patterns or known invoice domains
        is_invoice_url = bool(INVOICE_URL_PATTERNS.match(url))
        is_invoice_domain = any(domain in url for domain in INVOICE_DOMAINS)

        if is_invoice_url or is_invoice_domain:
            invoice_urls.append(url)

    return invoice_urls


def download_pdf_from_url(url: str, timeout: int = 30) -> tuple[str, bytes] | None:
    """Download a PDF from a URL. Returns (filename, pdf_bytes) or None."""
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "application/pdf,*/*",
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content_type = resp.headers.get("Content-Type", "")
            data = resp.read(10 * 1024 * 1024)  # Max 10MB

            # Check if we got a PDF
            if data[:4] == b"%PDF":
                # Try to get filename from Content-Disposition header
                cd = resp.headers.get("Content-Disposition", "")
                filename_match = re.search(r'filename[*]?="?([^";]+)"?', cd)
                if filename_match:
                    filename = filename_match.group(1).strip()
                else:
                    # Use last URL segment as filename
                    filename = url.split("/")[-1].split("?")[0]
                    if not filename.lower().endswith(".pdf"):
                        filename = "downloaded_invoice.pdf"
                return (filename, data)

            # If it's an HTML page (Stripe invoice page), we can't download the PDF
            # directly — that requires a browser. Skip these.
            if b"<html" in data[:1000].lower():
                logger.debug("URL %s returned HTML, not a PDF — skipping (needs browser)", url)
                return None

    except (urllib.error.URLError, urllib.error.HTTPError, OSError, TimeoutError) as e:
        logger.debug("Failed to download PDF from %s: %s", url, e)
    except Exception as e:
        logger.debug("Unexpected error downloading %s: %s", url, e)
    return None


_GENERIC_SENDER_NAMES = {
    "noreply", "no-reply", "no_reply", "info", "billing", "notifications",
    "notification", "support", "admin", "mailer", "mail", "service",
    "donotreply", "do-not-reply", "helpdesk", "postmaster", "webmaster",
    "automated", "system", "alert", "alerts",
}


def _is_generic_sender(name: str) -> bool:
    """Check if a sender name is generic (noreply, info, etc.)."""
    if not name or len(name.strip()) < 2:
        return True
    return name.strip().lower() in _GENERIC_SENDER_NAMES


class EmailScanner:
    def __init__(self, imap_server: str, imap_port: int, username: str, password: str):
        self.imap_server = imap_server
        self.imap_port = imap_port
        self.username = username
        self.password = password
        self._conn: imaplib.IMAP4_SSL | None = None

    def connect(self) -> None:
        self._conn = imaplib.IMAP4_SSL(self.imap_server, self.imap_port)
        self._conn.login(self.username, self.password)

    def disconnect(self) -> None:
        if self._conn:
            try:
                self._conn.logout()
            except Exception:
                pass
            self._conn = None

    def list_folders(self) -> list[str]:
        if not self._conn:
            raise RuntimeError("Not connected")
        _, data = self._conn.list()
        folders = []
        for item in data:
            if isinstance(item, bytes):
                match = re.search(rb'"([^"]*)"$|(\S+)$', item)
                if match:
                    name = (match.group(1) or match.group(2)).decode("utf-8", errors="replace")
                    folders.append(name)
        return folders

    def test_connection(self) -> tuple[bool, str, list[str]]:
        try:
            self.connect()
            folders = self.list_folders()
            self.disconnect()
            return True, "Verbinding succesvol.", folders
        except imaplib.IMAP4.error as e:
            return False, f"IMAP fout: {e}", []
        except Exception as e:
            return False, f"Verbindingsfout: {e}", []

    def scan_for_invoices(
        self,
        folders: list[str],
        since_uid: str | None,
        storage_path: Path,
        organize_by: str = "none",
        source_id: int | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict]:
        """Scan email folders for invoice emails with PDF attachments or invoice links.

        Finds invoices via:
        1. PDF attachments on emails with invoice keywords
        2. PDF attachments on any email (even without keywords)
        3. Invoice/receipt URLs in email body (downloaded directly)
        """
        if not self._conn:
            raise RuntimeError("Not connected")

        results = []
        latest_uid = since_uid

        for folder in folders:
            try:
                self._conn.select(folder, readonly=True)
            except imaplib.IMAP4.error:
                logger.warning("Could not select folder: %s", folder)
                continue

            # Search criteria
            search_parts = []
            if since_uid:
                search_parts.append(f"UID {since_uid}:*")
            if date_from:
                try:
                    imap_since = datetime.strptime(date_from, "%Y-%m-%d").strftime("%d-%b-%Y")
                    search_parts.append(f"SINCE {imap_since}")
                except ValueError:
                    pass

            if search_parts:
                search_query = " ".join(search_parts) if since_uid else f"({' '.join(search_parts)})"
                _, data = self._conn.uid("search", None, search_query)
            else:
                _, data = self._conn.uid("search", None, "ALL")

            if not data or not data[0]:
                continue

            uids = data[0].split()
            for uid_bytes in uids:
                uid = uid_bytes.decode("ascii")
                if since_uid and uid == since_uid:
                    continue

                try:
                    _, msg_data = self._conn.uid("fetch", uid, "(RFC822)")
                    if not msg_data or not msg_data[0]:
                        continue
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)

                    subject = decode_mime_header(msg.get("Subject", ""))
                    from_header = msg.get("From", "")
                    has_keywords = has_invoice_keywords(subject)

                    # --- Strategy 1 & 2: PDF attachments ---
                    attachments = extract_pdf_attachments(msg)

                    # --- Strategy 3: Invoice links in body ---
                    body_pdfs: list[tuple[str, bytes]] = []
                    if has_keywords and not attachments:
                        # Only try URL download for emails WITH invoice keywords
                        # but WITHOUT attachments (avoids downloading random links)
                        body = _get_email_body(msg)
                        invoice_urls = extract_invoice_urls(body)
                        for url in invoice_urls:
                            downloaded = download_pdf_from_url(url)
                            if downloaded:
                                body_pdfs.append(downloaded)
                                logger.info(
                                    "Downloaded PDF from email link: %s (%s)",
                                    downloaded[0], url[:80],
                                )
                                break  # One PDF per email is enough

                    all_pdfs = attachments + body_pdfs

                    # Skip if no PDFs found (neither attachment nor link)
                    if not all_pdfs and not has_keywords:
                        latest_uid = uid
                        continue
                    if not all_pdfs:
                        latest_uid = uid
                        continue

                    sender_name = extract_sender_name(from_header)
                    email_date_str = msg.get("Date", "")

                    for filename, pdf_data in all_pdfs:
                        result = self._process_attachment(
                            pdf_data=pdf_data,
                            original_filename=filename,
                            sender_name=sender_name,
                            email_date_str=email_date_str,
                            subject=subject,
                            from_header=from_header,
                            uid=uid,
                            storage_path=storage_path,
                            organize_by=organize_by,
                            source_id=source_id,
                        )
                        if result:
                            inv_date = result.get("invoice_date", "")
                            if date_from and inv_date < date_from:
                                logger.debug("Skipping invoice %s: date %s before %s", filename, inv_date, date_from)
                                saved = Path(result["stored_path"])
                                if saved.exists():
                                    saved.unlink()
                                continue
                            if date_to and inv_date > date_to:
                                logger.debug("Skipping invoice %s: date %s after %s", filename, inv_date, date_to)
                                saved = Path(result["stored_path"])
                                if saved.exists():
                                    saved.unlink()
                                continue
                            results.append(result)
                except Exception as e:
                    logger.warning("Failed to process UID %s: %s", uid, e)

                latest_uid = uid

        return results

    def _process_attachment(
        self,
        pdf_data: bytes,
        original_filename: str,
        sender_name: str,
        email_date_str: str,
        subject: str,
        from_header: str,
        uid: str,
        storage_path: Path,
        organize_by: str,
        source_id: int | None,
    ) -> dict | None:
        """Process a single PDF attachment. Save to disk, extract metadata."""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(pdf_data)
            tmp_path = Path(tmp.name)

        try:
            metadata = extract_pdf_metadata(tmp_path)
            invoice_date = metadata["date"]
            pdf_supplier = metadata["supplier"]

            if not invoice_date:
                try:
                    parsed = email.utils.parsedate_to_datetime(email_date_str)
                    invoice_date = parsed.strftime("%Y-%m-%d")
                except Exception:
                    invoice_date = datetime.now().strftime("%Y-%m-%d")

            supplier = sender_name
            if pdf_supplier and _is_generic_sender(sender_name):
                supplier = pdf_supplier
            if not supplier:
                supplier = "Onbekend"

            target_dir = storage_path
            if organize_by == "year":
                target_dir = storage_path / invoice_date[:4]
            elif organize_by == "supplier":
                target_dir = storage_path / supplier
            target_dir.mkdir(parents=True, exist_ok=True)

            stored_filename = build_invoice_filename(invoice_date, supplier)
            final_path = resolve_unique_path(target_dir, stored_filename)

            tmp_path.rename(final_path)

            file_hash = compute_file_hash(final_path)

            return {
                "source_type": "email",
                "source_id": source_id,
                "supplier_name": supplier,
                "invoice_date": invoice_date,
                "original_filename": original_filename,
                "stored_filename": final_path.name,
                "stored_path": str(final_path),
                "file_size_bytes": len(pdf_data),
                "file_hash": file_hash,
                "email_subject": subject,
                "email_from": decode_mime_header(from_header),
                "email_uid": uid,
                "status": "processed",
            }
        except Exception as e:
            logger.error("Failed to process attachment %s: %s", original_filename, e)
            return None
        finally:
            if tmp_path.exists():
                tmp_path.unlink()
