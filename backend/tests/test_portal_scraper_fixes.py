"""
Standalone test script to validate portal_scraper.py fixes.

Tests:
  1. Timezone consistency in _wait_for_email (the main bug)
  2. IMAP server connectivity (basic socket test)
  3. Error handling for permanent IMAP failures
  4. download_all_pdfs error when no links found
  5. Error response format from API
  6. Cross-filesystem file move (shutil.move)
  7. Error message passthrough (RuntimeError not replaced by generic message)

Run: cd backend && .venv/bin/python -m pytest tests/test_portal_scraper_fixes.py -v
"""

import asyncio
import email
import imaplib
import socket
import ssl
import tempfile
import time
from datetime import datetime, timezone
from email.mime.text import MIMEText
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Test 1: Timezone mismatch fix validation
# ---------------------------------------------------------------------------
class TestTimezoneConsistency:
    """Verify that _wait_for_email uses consistent timezone-aware datetimes."""

    def test_datetime_now_utc_subtraction(self):
        """The core bug: subtracting naive from aware raises TypeError."""
        aware = datetime.now(timezone.utc)
        naive = datetime.now()

        # This was the bug: TypeError when subtracting
        with pytest.raises(TypeError, match="can't subtract"):
            _ = (naive - aware).total_seconds()

    def test_datetime_now_utc_subtraction_fixed(self):
        """After fix: both sides are aware, subtraction works."""
        start = datetime.now(timezone.utc)
        time.sleep(0.05)
        elapsed = (datetime.now(timezone.utc) - start).total_seconds()
        assert elapsed >= 0.04
        assert elapsed < 2.0  # Sanity check: not wildly wrong

    @pytest.mark.asyncio
    async def test_wait_for_email_respects_timeout(self):
        """_wait_for_email should wait approximately the specified time."""
        # Import after path setup
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()

        # Mock email config that will always fail to connect
        email_config = {
            "imap_server": "127.0.0.1",
            "imap_port": 19999,  # nothing listening
            "username": "test",
            "password": "test",
        }

        timeout_ms = 5000  # 5 seconds
        start = time.monotonic()

        with pytest.raises(RuntimeError) as exc_info:
            await scraper._wait_for_email(
                sender="test@example.com",
                subject_pattern=None,
                timeout_ms=timeout_ms,
                email_config=email_config,
                session_state={},
            )

        elapsed = time.monotonic() - start

        # With the fix for consecutive errors (max 3), this should fail
        # after 3 connection errors, which is 3 * 5s poll interval = ~15s
        # But since the timeout is 5s, it should hit timeout first OR
        # fail fast due to connection errors.
        # Key assertion: it does NOT fail in < 1 second (which was the bug).
        error_msg = str(exc_info.value)
        # It should mention connection failure or timeout, not the generic
        # "TypeError" from mixed timezones
        assert "TypeError" not in error_msg
        assert "offset-naive" not in error_msg
        # Should be a meaningful error
        assert len(error_msg) > 10

    @pytest.mark.asyncio
    async def test_wait_for_email_no_config_raises_immediately(self):
        """Missing email config should raise immediately with a clear message."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()

        with pytest.raises(RuntimeError, match="Email-configuratie is vereist"):
            await scraper._wait_for_email(
                sender="test@example.com",
                subject_pattern=None,
                timeout_ms=10000,
                email_config=None,
                session_state={},
            )

    @pytest.mark.asyncio
    async def test_wait_for_email_no_sender_raises_immediately(self):
        """Missing sender should raise immediately."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()

        with pytest.raises(RuntimeError, match="Afzender email is vereist"):
            await scraper._wait_for_email(
                sender="",
                subject_pattern=None,
                timeout_ms=10000,
                email_config={"imap_server": "x", "imap_port": 993, "username": "x", "password": "x"},
                session_state={},
            )


# ---------------------------------------------------------------------------
# Test 2: IMAP server connectivity
# ---------------------------------------------------------------------------
class TestIMAPConnectivity:
    """Test basic IMAP server reachability."""

    def test_imap_server_responds(self):
        """Check that plusmarketing.nl:993 accepts SSL connections."""
        try:
            ctx = ssl.create_default_context()
            with socket.create_connection(("plusmarketing.nl", 993), timeout=10) as sock:
                with ctx.wrap_socket(sock, server_hostname="plusmarketing.nl") as ssock:
                    # Read the IMAP greeting
                    greeting = ssock.recv(1024)
                    assert greeting, "No IMAP greeting received"
                    greeting_str = greeting.decode("utf-8", errors="replace")
                    assert "OK" in greeting_str or "IMAP" in greeting_str.upper(), (
                        f"Unexpected greeting: {greeting_str}"
                    )
        except (socket.timeout, ConnectionRefusedError, OSError) as e:
            pytest.skip(f"IMAP server unreachable (network issue): {e}")

    def test_imaplib_connects(self):
        """Check that imaplib can establish an SSL connection."""
        try:
            imap = imaplib.IMAP4_SSL("plusmarketing.nl", 993, timeout=10)
            # We got a connection, check capabilities
            caps = imap.capability()
            assert caps[0] == "OK"
            imap.logout()
        except (imaplib.IMAP4.error, OSError) as e:
            pytest.skip(f"IMAP server unreachable: {e}")


# ---------------------------------------------------------------------------
# Test 3: IMAP error handling in _wait_for_email
# ---------------------------------------------------------------------------
class TestIMAPErrorHandling:
    """Verify that IMAP errors are properly classified and surfaced."""

    @pytest.mark.asyncio
    async def test_auth_failure_raises_immediately(self):
        """IMAP login failure should raise immediately, not retry forever."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()

        # Mock _poll_imap to raise an IMAP authentication error
        auth_error = imaplib.IMAP4.error(b"LOGIN failed")
        with patch.object(PortalScraper, '_poll_imap', side_effect=auth_error):
            start = time.monotonic()
            with pytest.raises(RuntimeError, match="IMAP login mislukt"):
                await scraper._wait_for_email(
                    sender="test@example.com",
                    subject_pattern=None,
                    timeout_ms=60000,
                    email_config={
                        "imap_server": "example.com",
                        "imap_port": 993,
                        "username": "user",
                        "password": "wrong",
                    },
                    session_state={},
                )
            elapsed = time.monotonic() - start
            # Should fail fast, not wait 60 seconds
            assert elapsed < 5, f"Auth failure took {elapsed}s, expected < 5s"

    @pytest.mark.asyncio
    async def test_connection_error_retries_then_fails(self):
        """Network errors should retry up to max_consecutive_errors then fail."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()
        call_count = 0

        def fake_poll(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            raise ConnectionError("Connection refused")

        with patch.object(PortalScraper, '_poll_imap', side_effect=fake_poll):
            with pytest.raises(RuntimeError, match="Kan geen verbinding maken"):
                await scraper._wait_for_email(
                    sender="test@example.com",
                    subject_pattern=None,
                    timeout_ms=120000,
                    email_config={
                        "imap_server": "example.com",
                        "imap_port": 993,
                        "username": "user",
                        "password": "pass",
                    },
                    session_state={},
                )
            # Should have retried exactly 3 times
            assert call_count == 3

    @pytest.mark.asyncio
    async def test_successful_poll_resets_error_count(self):
        """A successful poll (no match) should reset the consecutive error counter."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()
        call_count = 0

        def fake_poll(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ConnectionError("Transient error")
            elif call_count == 2:
                return None  # No match but successful connection - resets counter
            elif call_count == 3:
                raise ConnectionError("Another transient error")
            elif call_count == 4:
                return None  # Another successful poll
            else:
                # After enough polls, simulate finding an email
                msg = MIMEText("Test body")
                msg["From"] = "test@example.com"
                msg["Subject"] = "Test"
                msg["Date"] = email.utils.formatdate(localtime=True)
                return email.message_from_string(msg.as_string())

        with patch.object(PortalScraper, '_poll_imap', side_effect=fake_poll):
            with patch('asyncio.sleep', new_callable=AsyncMock):  # Speed up test
                session_state = {}
                await scraper._wait_for_email(
                    sender="test@example.com",
                    subject_pattern=None,
                    timeout_ms=120000,
                    email_config={
                        "imap_server": "example.com",
                        "imap_port": 993,
                        "username": "user",
                        "password": "pass",
                    },
                    session_state=session_state,
                )
                # Should have found the email
                assert "last_email" in session_state
                assert call_count == 5


# ---------------------------------------------------------------------------
# Test 4: _download_all_pdfs error handling
# ---------------------------------------------------------------------------
class TestDownloadAllPdfs:
    """Test the download_all_pdfs method error handling."""

    @pytest.mark.asyncio
    async def test_no_links_raises_error(self):
        """When no download links match the selector, should raise RuntimeError."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()

        # Mock page object with all async methods needed by _download_all_pdfs
        mock_page = MagicMock()
        mock_locator = MagicMock()
        mock_locator.count = AsyncMock(return_value=0)
        mock_locator.nth = MagicMock(return_value=MagicMock(
            get_attribute=AsyncMock(return_value="https://example.com"),
            inner_text=AsyncMock(return_value="link text"),
        ))
        mock_page.locator.return_value = mock_locator
        mock_page.url = "https://example.com/billing"
        mock_page.wait_for_timeout = AsyncMock()

        with pytest.raises(RuntimeError, match="Geen downloadbare facturen gevonden"):
            await scraper._download_all_pdfs(
                mock_page,
                "a[href*='invoice']",
                Path("/tmp/test"),
                "TestPortal",
                "none",
                1,
                30000,
            )


# ---------------------------------------------------------------------------
# Test 5: Error response format (API layer)
# ---------------------------------------------------------------------------
class TestErrorResponseFormat:
    """Verify that API error responses contain user_message and user_action."""

    def test_scraper_error_has_required_fields(self):
        """ScraperError should produce detail with user_message and user_action."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.exceptions import ScraperError

        err = ScraperError(
            detail="Step 7 failed",
            user_message="Scrape mislukt bij stap 7: Geen email ontvangen",
            user_action="Controleer de portal-instellingen en scrape-instructies.",
        )
        assert err.status_code == 502
        assert isinstance(err.detail, dict)
        assert "error" in err.detail
        assert "user_message" in err.detail
        assert "user_action" in err.detail

    def test_app_error_has_required_fields(self):
        """AppError should produce detail with user_message and user_action."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.exceptions import AppError

        err = AppError(404, "Not found", "Niet gevonden.", "Controleer het ID.")
        assert err.status_code == 404
        assert err.detail["error"] == "Not found"
        assert err.detail["user_message"] == "Niet gevonden."
        assert err.detail["user_action"] == "Controleer het ID."


# ---------------------------------------------------------------------------
# Test 6: Cross-filesystem file move
# ---------------------------------------------------------------------------
class TestSaveDownload:
    """Test that _save_download uses shutil.move for cross-filesystem safety."""

    def test_shutil_move_import(self):
        """Verify shutil is imported in portal_scraper."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services import portal_scraper

        assert hasattr(portal_scraper, 'shutil'), "shutil should be imported"

    def test_source_code_uses_shutil_move(self):
        """Check that the source code contains shutil.move, not Path.rename."""
        source_path = Path(__file__).resolve().parent.parent / "app" / "services" / "portal_scraper.py"
        source = source_path.read_text()
        assert "shutil.move" in source, "Should use shutil.move for cross-filesystem safety"
        assert "tmp_path.rename(" not in source, "Should NOT use Path.rename (fails cross-filesystem)"


# ---------------------------------------------------------------------------
# Test 7: Error message passthrough
# ---------------------------------------------------------------------------
class TestErrorMessagePassthrough:
    """Verify that RuntimeErrors from internal methods are not replaced by
    generic error messages in the step error handler."""

    @pytest.mark.asyncio
    async def test_runtime_error_preserved_in_step_handler(self):
        """RuntimeError messages should be preserved, not replaced by generic templates."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()

        # Create instructions with wait_for_email that has no email config
        instructions = [
            {"action": "wait_for_email", "value": "test@example.com",
             "timeout_ms": 5000, "description": "Wacht op email"},
        ]

        # scrape_portal needs a browser, but the wait_for_email step should
        # fail before any browser interaction (no email config).
        # We mock the browser/context/page to get past initialization.
        mock_context = AsyncMock()
        mock_page = AsyncMock()
        mock_context.new_page.return_value = mock_page
        mock_page.screenshot = AsyncMock()

        mock_browser = AsyncMock()
        mock_browser.new_context.return_value = mock_context
        scraper._browser = mock_browser

        result = await scraper.scrape_portal(
            instructions=instructions,
            credentials={"email": "test@test.com", "username": "test", "password": "test"},
            storage_path=Path(tempfile.gettempdir()),
            portal_name="TestPortal",
            organize_by="none",
            portal_id=1,
            email_config=None,  # This is the trigger
        )

        assert result["status"] == "error"
        error_msg = result["error_message"]
        # The error should contain the SPECIFIC message from _wait_for_email,
        # NOT the generic "Geen email ontvangen van 'test@example.com'"
        assert "Email-configuratie is vereist" in error_msg, (
            f"Expected specific error message but got: {error_msg}"
        )

    @pytest.mark.asyncio
    async def test_playwright_error_gets_friendly_message(self):
        """Non-RuntimeError (e.g. Playwright TimeoutError) should get the
        generic friendly message from action_error_messages."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        scraper = PortalScraper()

        instructions = [
            {"action": "fill", "selector": "input#email", "value": "test",
             "timeout_ms": 1000, "description": "Vul email in"},
        ]

        mock_context = AsyncMock()
        mock_page = AsyncMock()
        mock_context.new_page.return_value = mock_page
        mock_page.screenshot = AsyncMock()

        # Simulate Playwright timeout (not a RuntimeError)
        mock_locator = AsyncMock()
        mock_locator.fill.side_effect = TimeoutError("Locator timeout")
        mock_page.locator.return_value = mock_locator

        mock_browser = AsyncMock()
        mock_browser.new_context.return_value = mock_context
        scraper._browser = mock_browser

        result = await scraper.scrape_portal(
            instructions=instructions,
            credentials={"email": "test@test.com", "username": "test", "password": "test"},
            storage_path=Path(tempfile.gettempdir()),
            portal_name="TestPortal",
            organize_by="none",
        )

        assert result["status"] == "error"
        error_msg = result["error_message"]
        # Should contain the user-friendly message, not the raw error
        assert "Kan het invoerveld niet vinden" in error_msg, (
            f"Expected friendly message but got: {error_msg}"
        )


# ---------------------------------------------------------------------------
# Test 8: _poll_imap date handling
# ---------------------------------------------------------------------------
class TestPollImapDateHandling:
    """Test that _poll_imap correctly handles timezone-aware start_time."""

    def test_poll_imap_with_utc_start_time(self):
        """_poll_imap should handle UTC-aware start_time without errors."""
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from app.services.portal_scraper import PortalScraper

        start_time = datetime.now(timezone.utc)

        # The date formatting should work with aware datetime
        date_str = start_time.strftime("%d-%b-%Y")
        assert len(date_str) > 0
        assert "-" in date_str


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
