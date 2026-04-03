import asyncio
import email
import imaplib
import logging
import re
import shutil
import tempfile
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from playwright.async_api import async_playwright, Browser, BrowserContext

from app.services.pdf_processor import extract_pdf_metadata
from app.utils.file_hash import compute_file_hash
from app.utils.filename import build_invoice_filename, resolve_unique_path
from app.utils.url_validation import validate_url_safe

logger = logging.getLogger(__name__)


# Common CSS selectors for invoice download links (used as fallback)
INVOICE_FALLBACK_SELECTORS = [
    "a[href*='invoice']",
    "a[href*='receipt']",
    "a[href*='pdf']",
    "a[href*='download']",
    "a[href*='stripe.com']",
    "a[download]",
]

# Built-in portal templates
PORTAL_TEMPLATES = {
    "anthropic": {
        "name": "Anthropic",
        "login_url": "https://console.anthropic.com",
        "instructions": [
            {"action": "navigate", "value": "https://console.anthropic.com/login", "description": "Ga naar loginpagina"},
            {"action": "wait_for", "selector": "input#email, input[name='email'], input[type='email']", "timeout_ms": 15000, "description": "Wacht tot loginpagina geladen is"},
            {"action": "click_text", "value": "Reject All Cookies", "optional": True, "description": "Sluit cookie-banner (indien aanwezig)"},
            {"action": "wait", "value": "1", "description": "Wacht even"},
            {"action": "fill", "selector": "input#email, input[name='email'], input[type='email']", "value": "{{email}}", "description": "Vul e-mailadres in"},
            {"action": "click_text", "value": "Continue with email", "description": "Klik op doorgaan met email"},
            {"action": "wait_for_email", "value": "anthropic.com", "timeout_ms": 120000, "description": "Wacht op magic link email van Anthropic"},
            {"action": "follow_email_link", "value": "login|authenticate|verify|token|magic", "description": "Volg magic link om in te loggen"},
            {"action": "wait", "value": "8", "description": "Wacht op inloggen en redirect"},
            {"action": "navigate", "value": "https://console.anthropic.com/settings/billing", "description": "Ga naar facturering"},
            {"action": "wait", "value": "5", "description": "Wacht tot facturen geladen zijn"},
            {"action": "screenshot", "description": "Debug screenshot van facturenpagina"},
            {"action": "download_all_pdfs", "selector": "a[href*='invoice'], a[href*='receipt'], a[href*='pdf'], a[download]", "timeout_ms": 45000, "description": "Download alle facturen"},
        ],
    },
    "openai": {
        "name": "OpenAI",
        "login_url": "https://platform.openai.com",
        "instructions": [
            {"action": "navigate", "value": "https://platform.openai.com/login", "description": "Ga naar loginpagina"},
            {"action": "wait", "value": "3", "description": "Wacht tot loginpagina geladen is"},
            {"action": "fill", "selector": "input[name='username'], input[name='email'], input[type='email']", "value": "{{email}}", "description": "Vul e-mailadres in"},
            {"action": "click_text", "value": "Continue", "description": "Klik op doorgaan"},
            {"action": "wait", "value": "3", "description": "Wacht op wachtwoord-pagina"},
            {"action": "click_text", "value": "Continue with password", "optional": True, "description": "Kies wachtwoord-login (indien code-pagina)"},
            {"action": "wait", "value": "2", "description": "Wacht op wachtwoord-veld"},
            {"action": "fill", "selector": "input[name='password'], input[type='password']", "value": "{{password}}", "description": "Vul wachtwoord in"},
            {"action": "click_text", "value": "Continue", "description": "Klik op inloggen"},
            {"action": "wait", "value": "5", "description": "Wacht op inloggen en redirect"},
            {"action": "navigate", "value": "https://platform.openai.com/settings/organization/billing/history", "description": "Ga naar facturatiegeschiedenis"},
            {"action": "wait", "value": "5", "description": "Wacht tot facturen geladen zijn"},
            {"action": "screenshot", "description": "Debug screenshot van facturenpagina"},
            {"action": "download_all_pdfs", "selector": "a[href*='invoice'], a[href*='receipt'], a[href*='pdf'], a[download]", "timeout_ms": 45000, "description": "Download alle facturen"},
        ],
    },
    "kpn": {
        "name": "KPN",
        "login_url": "https://www.kpn.com/login",
        "instructions": [
            {"action": "navigate", "value": "https://www.kpn.com/login", "description": "Ga naar loginpagina"},
            {"action": "wait", "value": "3", "description": "Wacht tot loginpagina geladen is"},
            {"action": "click_text", "value": "Cookies accepteren", "optional": True, "description": "Sluit cookie-banner (indien aanwezig)"},
            {"action": "wait", "value": "1", "description": "Wacht even"},
            {"action": "fill", "selector": "input[id='username'], input[name='username'], input[type='email']", "value": "{{username}}", "description": "Vul gebruikersnaam in"},
            {"action": "fill", "selector": "input[id='password'], input[name='password'], input[type='password']", "value": "{{password}}", "description": "Vul wachtwoord in"},
            {"action": "click", "selector": "button[type='submit']", "description": "Klik op inloggen"},
            {"action": "wait", "value": "5", "description": "Wacht op inloggen"},
            {"action": "navigate", "value": "https://www.kpn.com/mijn-kpn/facturen", "description": "Ga naar facturen"},
            {"action": "wait", "value": "5", "description": "Wacht tot facturen geladen zijn"},
            {"action": "screenshot", "description": "Debug screenshot van facturenpagina"},
            {"action": "download_all_pdfs", "selector": "a[href*='factuur'], a[href*='invoice'], a[href*='pdf'], a[download]", "timeout_ms": 45000, "description": "Download alle facturen"},
        ],
    },
}


class PortalScraper:
    def __init__(self) -> None:
        self._playwright = None
        self._browser: Browser | None = None

    async def start(self, headless: bool = True) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._headless = headless

    async def stop(self) -> None:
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
        captcha_api_key: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict:
        """Execute scrape instructions for a portal.

        Args:
            date_from: Only keep invoices on or after this date (YYYY-MM-DD).
            date_to: Only keep invoices on or before this date (YYYY-MM-DD).
        """
        # Use headless mode when captcha solver is available, headed otherwise
        want_headless = captcha_api_key is not None
        if not self._browser:
            await self.start(headless=want_headless)
        elif getattr(self, '_headless', True) != want_headless:
            await self.stop()
            await self.start(headless=want_headless)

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

        session_state: dict = {}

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
            "fill_email_code": "Geen verificatiecode gevonden in de ontvangen email.",
        }

        try:
            for i, step in enumerate(instructions):
                action = step.get("action", "")
                selector = step.get("selector")
                value = step.get("value", "")
                text = step.get("text", "")
                timeout = step.get("timeout_ms", 30000)
                description = step.get("description", f"Stap {i + 1}")

                value = self._replace_templates(value, credentials)

                try:
                    if action == "fill":
                        locator = page.locator(selector)
                        await locator.fill(value, timeout=timeout)
                        actual = await locator.input_value()
                        if not actual and value:
                            logger.info("fill() didn't work for '%s', falling back to type()", selector)
                            await locator.click()
                            await locator.press_sequentially(value, delay=50)

                    elif action == "click":
                        await page.locator(selector).click(timeout=timeout)

                    elif action == "click_text":
                        target_text = text or value
                        await page.get_by_text(target_text, exact=False).first.click(timeout=timeout)

                    elif action == "wait":
                        seconds = float(value) if value else 1
                        await page.wait_for_timeout(seconds * 1000)

                    elif action == "wait_for":
                        await page.locator(selector).wait_for(state="visible", timeout=timeout)

                    elif action == "navigate":
                        validate_url_safe(value)
                        await page.goto(value, timeout=timeout)
                        await self._try_solve_captcha(page, captcha_api_key)

                    elif action == "download_pdf":
                        invoices = await self._download_pdf(
                            page, selector, storage_path, portal_name,
                            organize_by, portal_id, timeout, date_from, date_to,
                        )
                        result["invoices"].extend(invoices)
                        result["invoices_found"] += len(invoices)

                    elif action == "download_all_pdfs":
                        invoices = await self._download_all_pdfs(
                            page, selector, storage_path, portal_name,
                            organize_by, portal_id, timeout, date_from, date_to,
                        )
                        result["invoices"].extend(invoices)
                        result["invoices_found"] += len(invoices)

                    elif action == "screenshot":
                        debug_dir = storage_path.parent / "debug"
                        debug_dir.mkdir(parents=True, exist_ok=True)
                        screenshot_path = debug_dir / f"{portal_name}_{i}.png"
                        await page.screenshot(path=str(screenshot_path))

                    elif action == "wait_for_email":
                        await self._wait_for_email(
                            sender=value,
                            subject_pattern=selector,
                            timeout_ms=timeout,
                            email_config=email_config,
                            session_state=session_state,
                        )

                    elif action == "follow_email_link":
                        await self._follow_email_link(
                            url_pattern=value, page=page, session_state=session_state,
                        )

                    elif action == "fill_email_code":
                        code = self._extract_email_code(
                            session_state=session_state,
                            code_pattern=value or r'\b(\d{6})\b',
                        )
                        await page.locator(selector).fill(code, timeout=timeout)
                        logger.info("Verificatiecode '%s' ingevuld", code)

                except Exception as step_error:
                    is_optional = step.get("optional", False)
                    if is_optional:
                        logger.info("Optionele stap %d (%s) overgeslagen: %s", i + 1, description, step_error)
                        result["steps_completed"] = i + 1
                        continue

                    if isinstance(step_error, RuntimeError):
                        friendly = str(step_error)
                    else:
                        friendly = action_error_messages.get(action, str(step_error))
                        if action == "click_text":
                            friendly = friendly.replace("{text}", text or value)
                        elif action == "wait_for_email":
                            friendly = friendly.replace("{sender}", value or "onbekend")
                    raise RuntimeError(f"Stap {i + 1} ({description}) mislukt: {friendly}") from step_error

                result["steps_completed"] = i + 1

            result["status"] = "success"

        except Exception as e:
            logger.error("Scrape error at step %d: %s", result["steps_completed"], e)
            result["status"] = "error"
            result["error_message"] = str(e)
            try:
                debug_dir = storage_path.parent / "debug" if storage_path else Path(tempfile.gettempdir())
                debug_dir.mkdir(parents=True, exist_ok=True)
                screenshot_path = debug_dir / f"error_{portal_name}_{datetime.now():%Y%m%d_%H%M%S}.png"
                await page.screenshot(path=str(screenshot_path))
                result["screenshot_path"] = str(screenshot_path)
            except Exception:
                pass
        finally:
            await context.close()

        return result

    @staticmethod
    async def _try_solve_captcha(page, captcha_api_key: str | None) -> None:
        from app.services.captcha_solver import CaptchaSolver
        await page.wait_for_timeout(1500)
        sitekey = await CaptchaSolver.detect_turnstile(page)
        if not sitekey:
            return
        if not captcha_api_key:
            logger.info("Captcha gedetecteerd, wachtend op handmatige oplossing...")
            for _ in range(60):
                await page.wait_for_timeout(1000)
                if not await CaptchaSolver.detect_turnstile(page):
                    logger.info("Captcha handmatig opgelost")
                    return
            logger.warning("Captcha niet opgelost binnen 60 seconden")
            return
        solver = CaptchaSolver(captcha_api_key)
        token = await solver.solve_turnstile(sitekey, page.url)
        if token:
            await CaptchaSolver.inject_token(page, token)
            await page.wait_for_timeout(3000)

    def _replace_templates(self, value: str, credentials: dict[str, str]) -> str:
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

    async def _wait_for_email(self, sender, subject_pattern, timeout_ms, email_config, session_state):
        if not email_config:
            raise RuntimeError("Email-configuratie is vereist voor deze stap.")
        if not sender:
            raise RuntimeError("Afzender email is vereist voor wait_for_email stap.")

        from datetime import timedelta
        search_start_time = datetime.now(timezone.utc) - timedelta(seconds=60)
        poll_start_time = datetime.now(timezone.utc)
        timeout_seconds = timeout_ms / 1000
        consecutive_errors = 0

        while True:
            if (datetime.now(timezone.utc) - poll_start_time).total_seconds() >= timeout_seconds:
                raise RuntimeError(f"Geen email ontvangen van '{sender}' binnen de wachttijd.")
            try:
                msg = await asyncio.to_thread(
                    self._poll_imap, email_config, sender, subject_pattern, search_start_time
                )
                if msg:
                    session_state["last_email"] = msg
                    return
                consecutive_errors = 0
            except (imaplib.IMAP4.error, imaplib.IMAP4.abort) as e:
                error_str = str(e).lower()
                if any(k in error_str for k in ("login", "auth", "credential")):
                    raise RuntimeError(f"IMAP login mislukt: {e}") from e
                consecutive_errors += 1
                if consecutive_errors >= 3:
                    raise RuntimeError(f"IMAP verbinding mislukt: {e}") from e
            except (ConnectionError, OSError, TimeoutError) as e:
                consecutive_errors += 1
                if consecutive_errors >= 3:
                    raise RuntimeError(f"Kan geen verbinding maken met mailserver: {e}") from e
            except Exception as e:
                raise RuntimeError(f"Onverwachte fout bij email: {e}") from e
            await asyncio.sleep(5)

    @staticmethod
    def _poll_imap(email_config, sender, subject_pattern, start_time):
        imap = imaplib.IMAP4_SSL(email_config["imap_server"], int(email_config["imap_port"]))
        try:
            imap.login(email_config["username"], email_config["password"])
            imap.select("INBOX")
            date_str = start_time.strftime("%d-%b-%Y")
            _, msg_ids = imap.search(None, f'(FROM "{sender}" SINCE {date_str})')
            if not msg_ids[0]:
                return None
            for msg_id in reversed(msg_ids[0].split()):
                _, msg_data = imap.fetch(msg_id, "(RFC822)")
                if not msg_data or not msg_data[0]:
                    continue
                raw = msg_data[0][1] if isinstance(msg_data[0], tuple) else msg_data[0]
                msg = email.message_from_bytes(raw)
                date_header = msg.get("Date")
                if date_header:
                    try:
                        email_date = parsedate_to_datetime(date_header)
                        if email_date.tzinfo is None:
                            email_date = email_date.replace(tzinfo=timezone.utc)
                        aware_start = start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)
                        if email_date < aware_start:
                            continue
                    except (ValueError, TypeError):
                        continue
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

    async def _follow_email_link(self, url_pattern, page, session_state):
        last_email = session_state.get("last_email")
        if not last_email:
            raise RuntimeError("Geen email beschikbaar.")
        body = ""
        if last_email.is_multipart():
            for part in last_email.walk():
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
            p = last_email.get_payload(decode=True)
            if p:
                body = p.decode("utf-8", errors="replace")
        if not body:
            raise RuntimeError("Geen downloadlink gevonden in de ontvangen email.")
        urls = re.findall(r'https?://[^\s<>"\']+', body)
        asset_ext = re.compile(r'\.(png|jpg|jpeg|gif|svg|ico|css|js|woff2?|ttf|eot)(\?|$)', re.IGNORECASE)
        urls = [u for u in urls if not asset_ext.search(u)]
        matching = [u for u in urls if re.search(url_pattern, u, re.IGNORECASE)] if url_pattern else urls
        if not matching:
            raise RuntimeError("Geen downloadlink gevonden in de ontvangen email.")
        await page.goto(matching[0], wait_until="domcontentloaded")

    @staticmethod
    def _extract_email_code(session_state, code_pattern=r'\b(\d{6})\b'):
        last_email = session_state.get("last_email")
        if not last_email:
            raise RuntimeError("Geen email beschikbaar.")
        body = ""
        if last_email.is_multipart():
            for part in last_email.walk():
                ct = part.get_content_type()
                if ct == "text/plain":
                    p = part.get_payload(decode=True)
                    if p:
                        body = p.decode("utf-8", errors="replace")
                        break
                elif ct == "text/html" and not body:
                    p = part.get_payload(decode=True)
                    if p:
                        body = p.decode("utf-8", errors="replace")
        else:
            p = last_email.get_payload(decode=True)
            if p:
                body = p.decode("utf-8", errors="replace")
        if not body:
            raise RuntimeError("Geen verificatiecode gevonden.")
        match = re.search(code_pattern, body)
        if not match:
            raise RuntimeError("Geen verificatiecode gevonden in de email.")
        return match.group(1) if match.lastindex else match.group(0)

    # ── Download helpers ──────────────────────────────────────────────

    async def _download_pdf(
        self, page, selector, storage_path, portal_name,
        organize_by, portal_id, timeout, date_from=None, date_to=None,
    ):
        async with page.expect_download(timeout=timeout) as dl_info:
            await page.locator(selector).first.click()
        download = await dl_info.value
        return await self._save_download(
            download, storage_path, portal_name, organize_by, portal_id, date_from, date_to,
        )

    async def _download_all_pdfs(
        self, page, selector, storage_path, portal_name,
        organize_by, portal_id, timeout, date_from=None, date_to=None,
    ):
        links = page.locator(selector)
        count = await links.count()

        if count == 0:
            await page.wait_for_timeout(3000)
            count = await links.count()

        if count == 0:
            for fallback in INVOICE_FALLBACK_SELECTORS:
                if fallback in selector:
                    continue
                fb = page.locator(fallback)
                fc = await fb.count()
                if fc > 0:
                    links, count = fb, fc
                    break

        if count == 0:
            raise RuntimeError(
                f"Geen downloadbare facturen gevonden op de pagina ({page.url})."
            )

        logger.info("Found %d potential download elements", count)
        all_invoices = []
        for i in range(count):
            try:
                invoices = await self._click_and_download(
                    page, links.nth(i), storage_path, portal_name,
                    organize_by, portal_id, timeout, i, date_from, date_to,
                )
                all_invoices.extend(invoices)
            except Exception as e:
                logger.warning("Failed to download PDF %d: %s", i, e)
        return all_invoices

    async def _click_and_download(
        self, page, element, storage_path, portal_name,
        organize_by, portal_id, timeout, index, date_from=None, date_to=None,
    ):
        context = page.context

        # Try direct download first
        try:
            async with page.expect_download(timeout=10000) as dl_info:
                await element.click()
            download = await dl_info.value
            return await self._save_download(
                download, storage_path, portal_name, organize_by, portal_id, date_from, date_to,
            )
        except Exception:
            pass

        # Check for new tab (Stripe etc.)
        pages = context.pages
        if len(pages) > 1:
            new_page = pages[-1]
            logger.info("Link %d opened new tab: %s", index, new_page.url)
            try:
                await new_page.wait_for_load_state("domcontentloaded", timeout=15000)
            except Exception:
                pass

            for btn_text in ("Download invoice", "Download receipt", "Download PDF", "Download"):
                try:
                    btn = new_page.get_by_text(btn_text, exact=False).first
                    if await btn.count() > 0:
                        async with new_page.expect_download(timeout=timeout) as dl_info:
                            await btn.click()
                        download = await dl_info.value
                        invoices = await self._save_download(
                            download, storage_path, portal_name, organize_by, portal_id,
                            date_from, date_to,
                        )
                        await new_page.close()
                        return invoices
                except Exception as e:
                    logger.debug("Button '%s' failed on new tab: %s", btn_text, e)

            await new_page.close()
            return []

        # Fallback
        async with page.expect_download(timeout=timeout) as dl_info:
            await element.click()
        download = await dl_info.value
        return await self._save_download(
            download, storage_path, portal_name, organize_by, portal_id, date_from, date_to,
        )

    async def _save_download(
        self, download, storage_path: Path, portal_name: str,
        organize_by: str, portal_id: int | None,
        date_from: str | None = None, date_to: str | None = None,
    ) -> list[dict]:
        """Save a downloaded file, extract metadata, filter by date, rename properly."""
        tmp_path = Path(tempfile.mktemp(suffix=".pdf"))
        await download.save_as(str(tmp_path))

        # MIME type validation
        with open(tmp_path, "rb") as f:
            header = f.read(4)
        if header != b"%PDF":
            tmp_path.unlink()
            return []

        # Extract metadata
        metadata = extract_pdf_metadata(tmp_path)
        invoice_date = metadata["date"] or datetime.now().strftime("%Y-%m-%d")
        supplier = portal_name

        # ── Date filter: skip invoices outside the scan period ──
        if date_from and invoice_date < date_from:
            tmp_path.unlink()
            logger.info("Skipped out-of-period invoice: %s date=%s < %s", supplier, invoice_date, date_from)
            return []
        if date_to and invoice_date > date_to:
            tmp_path.unlink()
            logger.info("Skipped out-of-period invoice: %s date=%s > %s", supplier, invoice_date, date_to)
            return []

        # Determine target directory
        target_dir = storage_path
        if organize_by == "year":
            target_dir = storage_path / invoice_date[:4]
        elif organize_by == "supplier":
            target_dir = storage_path / supplier
        target_dir.mkdir(parents=True, exist_ok=True)

        stored_filename = build_invoice_filename(invoice_date, supplier)
        final_path = resolve_unique_path(target_dir, stored_filename)
        shutil.move(str(tmp_path), str(final_path))

        file_hash = compute_file_hash(final_path)

        return [{
            "source_type": "portal",
            "source_id": portal_id,
            "supplier_name": supplier,
            "invoice_date": invoice_date,
            "original_filename": download.suggested_filename,
            "stored_filename": final_path.name,
            "stored_path": str(final_path),
            "file_size_bytes": final_path.stat().st_size,
            "file_hash": file_hash,
            "status": "processed",
        }]
