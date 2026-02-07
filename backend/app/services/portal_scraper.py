import asyncio
import email
import imaplib
import logging
import re
import tempfile
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

from playwright.async_api import async_playwright, Browser, BrowserContext

from app.services.pdf_processor import extract_pdf_metadata
from app.utils.filename import build_invoice_filename, resolve_unique_path

logger = logging.getLogger(__name__)


# Built-in portal templates
PORTAL_TEMPLATES = {
    "anthropic": {
        "name": "Anthropic",
        "login_url": "https://platform.claude.com/login",
        "instructions": [
            {"action": "navigate", "value": "https://platform.claude.com/login", "description": "Ga naar loginpagina"},
            {"action": "wait_for", "selector": "input[name='email']", "timeout_ms": 15000, "description": "Wacht tot loginpagina geladen is"},
            {"action": "fill", "selector": "input[name='email']", "value": "{{email}}", "description": "Vul e-mailadres in"},
            {"action": "click_text", "value": "Continue with email", "description": "Klik op 'Continue with email'"},
            {"action": "wait_for_email", "value": "no-reply@mail.anthropic.com", "timeout_ms": 120000, "description": "Wacht op magic link email"},
            {"action": "follow_email_link", "value": "anthropic\\.com|claude\\.com", "description": "Volg magic link om in te loggen"},
            {"action": "wait", "value": "5", "description": "Wacht op inloggen"},
            {"action": "navigate", "value": "https://platform.claude.com/settings/billing", "description": "Ga naar facturering"},
            {"action": "wait", "value": "3", "description": "Wacht op laden"},
            {"action": "download_all_pdfs", "selector": "a[href*='invoice']", "description": "Download alle facturen"},
        ],
    },
    "openai": {
        "name": "OpenAI",
        "login_url": "https://platform.openai.com/login",
        "instructions": [
            {"action": "fill", "selector": "input[name='email']", "value": "{{email}}", "description": "Vul e-mailadres in"},
            {"action": "click", "selector": "button[type='submit']", "description": "Klik op doorgaan"},
            {"action": "fill", "selector": "input[name='password']", "value": "{{password}}", "description": "Vul wachtwoord in"},
            {"action": "click", "selector": "button[type='submit']", "description": "Klik op inloggen"},
            {"action": "wait", "value": "3", "description": "Wacht op laden"},
            {"action": "navigate", "value": "https://platform.openai.com/settings/organization/billing/history", "description": "Ga naar facturatiegeschiedenis"},
            {"action": "download_all_pdfs", "selector": "a[href*='invoice']", "description": "Download alle facturen"},
        ],
    },
    "kpn": {
        "name": "KPN",
        "login_url": "https://www.kpn.com/login",
        "instructions": [
            {"action": "fill", "selector": "input[id='username']", "value": "{{username}}", "description": "Vul gebruikersnaam in"},
            {"action": "fill", "selector": "input[id='password']", "value": "{{password}}", "description": "Vul wachtwoord in"},
            {"action": "click", "selector": "button[type='submit']", "description": "Klik op inloggen"},
            {"action": "wait", "value": "3", "description": "Wacht op laden"},
            {"action": "navigate", "value": "https://www.kpn.com/mijn-kpn/facturen", "description": "Ga naar facturen"},
            {"action": "download_all_pdfs", "selector": "a[href*='factuur']", "description": "Download alle facturen"},
        ],
    },
}


class PortalScraper:
    def __init__(self) -> None:
        self._playwright = None
        self._browser: Browser | None = None

    async def start(self) -> None:
        """Start the Playwright browser."""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=True)

    async def stop(self) -> None:
        """Stop the Playwright browser."""
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        self._browser = None
        self._playwright = None

    async def scrape_portal(
        self,
        instructions: list[dict],
        credentials: dict[str, str],
        storage_path: Path,
        portal_name: str,
        organize_by: str = "none",
        portal_id: int | None = None,
        email_config: dict | None = None,
    ) -> dict:
        """Execute scrape instructions for a portal.

        Args:
            instructions: List of step dicts (action, selector, value, etc.)
            credentials: Dict with email, password, username keys
            storage_path: Base storage directory
            portal_name: Name of the portal/supplier
            organize_by: File organization strategy
            portal_id: Portal ID for database reference
            email_config: Dict with imap_server, imap_port, username, password
                for email-link based portals (optional)

        Returns:
            Dict with status, steps_completed, invoices_found, error_message
        """
        if not self._browser:
            await self.start()

        # New browser context per session (security: no shared cookies)
        context: BrowserContext = await self._browser.new_context()
        page = await context.new_page()

        result = {
            "status": "running",
            "steps_completed": 0,
            "total_steps": len(instructions),
            "invoices_found": 0,
            "error_message": None,
            "screenshot_path": None,
            "invoices": [],
        }

        # Session state shared across steps (e.g. for email-link flow)
        session_state: dict = {}

        # User-friendly error messages per action type
        action_error_messages = {
            "fill": "Kan het invoerveld niet vinden op de pagina. Mogelijk is de website gewijzigd.",
            "click": "Kan de knop of link niet vinden op de pagina. Mogelijk is de website gewijzigd.",
            "click_text": "Kan de tekst '{text}' niet vinden op de pagina. Mogelijk is de website gewijzigd.",
            "wait": "De pagina laadde niet op tijd. Probeer het later opnieuw.",
            "wait_for": "Het verwachte element verscheen niet op de pagina. Probeer het later opnieuw.",
            "navigate": "Kon de pagina niet laden. Controleer de URL en je internetverbinding.",
            "download_pdf": "Geen downloadbare factuur gevonden op de pagina.",
            "download_all_pdfs": "Geen downloadbare facturen gevonden op de pagina.",
            "wait_for_email": "Geen email ontvangen van '{sender}' binnen de wachttijd. Controleer je emailconfiguratie.",
            "follow_email_link": "Geen downloadlink gevonden in de ontvangen email.",
        }

        try:
            for i, step in enumerate(instructions):
                action = step.get("action", "")
                selector = step.get("selector")
                value = step.get("value", "")
                text = step.get("text", "")
                timeout = step.get("timeout_ms", 30000)
                description = step.get("description", f"Stap {i + 1}")

                # Replace template variables
                value = self._replace_templates(value, credentials)

                try:
                    if action == "fill":
                        await page.locator(selector).fill(value, timeout=timeout)

                    elif action == "click":
                        await page.locator(selector).click(timeout=timeout)

                    elif action == "click_text":
                        # Text-based click: find element by visible text
                        target_text = text or value
                        await page.get_by_text(target_text, exact=False).first.click(timeout=timeout)

                    elif action == "wait":
                        seconds = float(value) if value else 1
                        await page.wait_for_timeout(seconds * 1000)

                    elif action == "wait_for":
                        await page.locator(selector).wait_for(
                            state="visible", timeout=timeout
                        )

                    elif action == "navigate":
                        await page.goto(value, timeout=timeout)

                    elif action == "download_pdf":
                        invoices = await self._download_pdf(
                            page, selector, storage_path, portal_name,
                            organize_by, portal_id, timeout,
                        )
                        result["invoices"].extend(invoices)
                        result["invoices_found"] += len(invoices)

                    elif action == "download_all_pdfs":
                        invoices = await self._download_all_pdfs(
                            page, selector, storage_path, portal_name,
                            organize_by, portal_id, timeout,
                        )
                        result["invoices"].extend(invoices)
                        result["invoices_found"] += len(invoices)

                    elif action == "screenshot":
                        debug_dir = storage_path.parent / "debug"
                        debug_dir.mkdir(parents=True, exist_ok=True)
                        screenshot_path = debug_dir / f"{portal_name}_{i}.png"
                        await page.screenshot(path=str(screenshot_path))

                    elif action == "wait_for_email":
                        sender = value
                        subject_pattern = selector  # optional
                        email_timeout = timeout
                        await self._wait_for_email(
                            sender=sender,
                            subject_pattern=subject_pattern,
                            timeout_ms=email_timeout,
                            email_config=email_config,
                            session_state=session_state,
                        )

                    elif action == "follow_email_link":
                        url_pattern = value
                        await self._follow_email_link(
                            url_pattern=url_pattern,
                            page=page,
                            session_state=session_state,
                        )

                except Exception as step_error:
                    # Build user-friendly error for this specific step
                    friendly = action_error_messages.get(action, str(step_error))
                    if action == "click_text":
                        friendly = friendly.replace("{text}", text or value)
                    elif action == "wait_for_email":
                        friendly = friendly.replace("{sender}", value or "onbekend")
                    error_detail = f"Stap {i + 1} ({description}) mislukt: {friendly}"
                    raise RuntimeError(error_detail) from step_error

                result["steps_completed"] = i + 1

            result["status"] = "success"

        except Exception as e:
            logger.error("Scrape error at step %d: %s", result["steps_completed"], e)
            result["status"] = "error"
            result["error_message"] = str(e)

            # Take debug screenshot
            try:
                debug_dir = storage_path.parent / "debug" if storage_path else Path(tempfile.gettempdir())
                debug_dir.mkdir(parents=True, exist_ok=True)
                screenshot_path = debug_dir / f"error_{portal_name}_{datetime.now():%Y%m%d_%H%M%S}.png"
                await page.screenshot(path=str(screenshot_path))
                result["screenshot_path"] = str(screenshot_path)
            except Exception:
                pass

        finally:
            # Destroy context (security: no leftover cookies)
            await context.close()

        return result

    def _replace_templates(self, value: str, credentials: dict[str, str]) -> str:
        """Replace template variables in a value string."""
        if not value:
            return value
        replacements = {
            "{{email}}": credentials.get("email", ""),
            "{{username}}": credentials.get("username", ""),
            "{{password}}": credentials.get("password", ""),
            "{{today}}": datetime.now().strftime("%Y-%m-%d"),
            "{{year}}": str(datetime.now().year),
        }
        for key, val in replacements.items():
            value = value.replace(key, val)
        return value

    async def _wait_for_email(
        self,
        sender: str,
        subject_pattern: str | None,
        timeout_ms: int,
        email_config: dict | None,
        session_state: dict,
    ) -> None:
        """Poll IMAP for a new email from sender within timeout."""
        if not email_config:
            raise RuntimeError(
                "Email-configuratie is vereist voor deze stap. "
                "Voeg eerst een emailaccount toe via Email-instellingen."
            )

        if not sender:
            raise RuntimeError("Afzender email is vereist voor wait_for_email stap.")

        start_time = datetime.now()
        timeout_seconds = timeout_ms / 1000
        poll_interval = 5  # seconds

        while True:
            elapsed = (datetime.now() - start_time).total_seconds()
            if elapsed >= timeout_seconds:
                raise RuntimeError(
                    f"Geen email ontvangen van '{sender}' binnen de wachttijd. "
                    "Controleer je emailconfiguratie."
                )

            try:
                msg = await asyncio.to_thread(
                    self._poll_imap, email_config, sender, subject_pattern, start_time
                )
                if msg:
                    session_state["last_email"] = msg
                    logger.info("Email ontvangen van %s", sender)
                    return
            except Exception as e:
                logger.warning("IMAP poll fout: %s", e)

            await asyncio.sleep(poll_interval)

    @staticmethod
    def _poll_imap(
        email_config: dict,
        sender: str,
        subject_pattern: str | None,
        start_time: datetime,
    ) -> email.message.Message | None:
        """Connect to IMAP and search for a matching email (runs in thread)."""
        imap = imaplib.IMAP4_SSL(
            email_config["imap_server"],
            int(email_config["imap_port"]),
        )
        try:
            imap.login(email_config["username"], email_config["password"])
            imap.select("INBOX")

            # Search for emails from sender received today
            date_str = start_time.strftime("%d-%b-%Y")
            _, msg_ids = imap.search(
                None, f'(FROM "{sender}" SINCE {date_str})'
            )

            if not msg_ids[0]:
                return None

            # Check messages in reverse order (newest first)
            for msg_id in reversed(msg_ids[0].split()):
                _, msg_data = imap.fetch(msg_id, "(RFC822)")
                if not msg_data or not msg_data[0]:
                    continue

                raw_email = msg_data[0]
                if isinstance(raw_email, tuple):
                    raw_email = raw_email[1]

                msg = email.message_from_bytes(raw_email)

                # Check if email was received after start_time
                date_header = msg.get("Date")
                if date_header:
                    try:
                        email_date = parsedate_to_datetime(date_header)
                        # Make start_time timezone-aware if email_date is
                        if email_date.tzinfo and not start_time.tzinfo:
                            from datetime import timezone
                            aware_start = start_time.replace(tzinfo=timezone.utc)
                        else:
                            aware_start = start_time
                        if email_date < aware_start:
                            continue
                    except (ValueError, TypeError):
                        pass  # If we can't parse date, include the email

                # Optional subject filter
                if subject_pattern:
                    subject = msg.get("Subject", "")
                    if not re.search(subject_pattern, subject, re.IGNORECASE):
                        continue

                return msg

            return None
        finally:
            try:
                imap.logout()
            except Exception:
                pass

    async def _follow_email_link(
        self,
        url_pattern: str,
        page,
        session_state: dict,
    ) -> None:
        """Extract a URL from the last received email and navigate to it."""
        last_email = session_state.get("last_email")
        if not last_email:
            raise RuntimeError(
                "Geen email beschikbaar. Voeg een 'Wacht op email' stap toe "
                "vóór deze stap."
            )

        # Extract email body (HTML preferred, fallback to plain text)
        body = ""
        if last_email.is_multipart():
            for part in last_email.walk():
                content_type = part.get_content_type()
                if content_type == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        body = payload.decode("utf-8", errors="replace")
                        break
                elif content_type == "text/plain" and not body:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body = payload.decode("utf-8", errors="replace")
        else:
            payload = last_email.get_payload(decode=True)
            if payload:
                body = payload.decode("utf-8", errors="replace")

        if not body:
            raise RuntimeError("Geen downloadlink gevonden in de ontvangen email.")

        # Extract all URLs
        urls = re.findall(r'https?://[^\s<>"\']+', body)
        if not urls:
            raise RuntimeError("Geen downloadlink gevonden in de ontvangen email.")

        # Filter by pattern
        if url_pattern:
            matching = [u for u in urls if re.search(url_pattern, u, re.IGNORECASE)]
        else:
            matching = urls

        if not matching:
            raise RuntimeError("Geen downloadlink gevonden in de ontvangen email.")

        target_url = matching[0]
        logger.info("Navigeren naar email link: %s", target_url)
        await page.goto(target_url, wait_until="domcontentloaded")

    async def _download_pdf(
        self, page, selector: str, storage_path: Path, portal_name: str,
        organize_by: str, portal_id: int | None, timeout: int,
    ) -> list[dict]:
        """Download a single PDF from a link."""
        async with page.expect_download(timeout=timeout) as download_info:
            await page.locator(selector).first.click()
        download = await download_info.value

        return await self._save_download(
            download, storage_path, portal_name, organize_by, portal_id
        )

    async def _download_all_pdfs(
        self, page, selector: str, storage_path: Path, portal_name: str,
        organize_by: str, portal_id: int | None, timeout: int,
    ) -> list[dict]:
        """Download all PDFs matching a selector."""
        links = page.locator(selector)
        count = await links.count()
        all_invoices = []

        for i in range(count):
            try:
                async with page.expect_download(timeout=timeout) as download_info:
                    await links.nth(i).click()
                download = await download_info.value
                invoices = await self._save_download(
                    download, storage_path, portal_name, organize_by, portal_id
                )
                all_invoices.extend(invoices)
            except Exception as e:
                logger.warning("Failed to download PDF %d: %s", i, e)

        return all_invoices

    async def _save_download(
        self, download, storage_path: Path, portal_name: str,
        organize_by: str, portal_id: int | None,
    ) -> list[dict]:
        """Save a downloaded file, extract metadata, rename properly."""
        # Save to temp location first
        tmp_path = Path(tempfile.mktemp(suffix=".pdf"))
        await download.save_as(str(tmp_path))

        # MIME type validation: check PDF magic bytes
        with open(tmp_path, "rb") as f:
            header = f.read(4)
        if header != b"%PDF":
            tmp_path.unlink()
            logger.warning("Downloaded file is not a valid PDF")
            return []

        # Extract metadata
        metadata = extract_pdf_metadata(tmp_path)
        invoice_date = metadata["date"] or datetime.now().strftime("%Y-%m-%d")
        supplier = metadata["supplier"] or portal_name

        # Determine target directory
        target_dir = storage_path
        if organize_by == "year":
            target_dir = storage_path / invoice_date[:4]
        elif organize_by == "supplier":
            target_dir = storage_path / supplier
        target_dir.mkdir(parents=True, exist_ok=True)

        # Build filename
        stored_filename = build_invoice_filename(invoice_date, supplier)
        final_path = resolve_unique_path(target_dir, stored_filename)

        # Move file
        tmp_path.rename(final_path)

        return [{
            "source_type": "portal",
            "source_id": portal_id,
            "supplier_name": supplier,
            "invoice_date": invoice_date,
            "original_filename": download.suggested_filename,
            "stored_filename": final_path.name,
            "stored_path": str(final_path),
            "file_size_bytes": final_path.stat().st_size,
            "status": "processed",
        }]
