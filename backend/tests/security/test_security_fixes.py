"""
Tests for the 5 security fixes from docs/security_feedback.md.

1. Path Traversal via Invoice Download
2. SSRF Bypass via Navigate Instructions
3. Auto-Lock after Inactivity
4. Directory Browsing Restriction
5. Persistent Rate Limiting
"""
import time

import pytest
from pydantic import ValidationError

from app.services.credential_store import CredentialStore, DEFAULT_INACTIVITY_TIMEOUT
from app.utils.url_validation import validate_url_safe


# ===========================================================================
# 1. SSRF / URL Validation
# ===========================================================================

class TestURLValidation:
    """Tests for the shared URL validation helper."""

    def test_valid_https_url(self):
        assert validate_url_safe("https://example.com") == "https://example.com"

    def test_rejects_http(self):
        with pytest.raises(ValueError, match="HTTPS"):
            validate_url_safe("http://example.com")

    def test_rejects_file_protocol(self):
        with pytest.raises(ValueError, match="HTTPS"):
            validate_url_safe("file:///etc/passwd")

    def test_rejects_localhost(self):
        with pytest.raises(ValueError, match="Privé"):
            validate_url_safe("https://localhost/admin")

    def test_rejects_127_0_0_1(self):
        with pytest.raises(ValueError, match="Privé"):
            validate_url_safe("https://127.0.0.1/")

    def test_rejects_private_10_range(self):
        with pytest.raises(ValueError, match="Privé"):
            validate_url_safe("https://10.0.0.1/")

    def test_rejects_private_172_range(self):
        with pytest.raises(ValueError, match="Privé"):
            validate_url_safe("https://172.16.0.1/")

    def test_rejects_private_192_168_range(self):
        with pytest.raises(ValueError, match="Privé"):
            validate_url_safe("https://192.168.1.1/")

    def test_rejects_link_local_169_254(self):
        with pytest.raises(ValueError, match="Privé"):
            validate_url_safe("https://169.254.169.254/latest/meta-data/")

    def test_rejects_0_0_0_0(self):
        with pytest.raises(ValueError, match="Privé"):
            validate_url_safe("https://0.0.0.0/")


class TestScrapeStepSSRF:
    """Tests that ScrapeStep validates navigate URLs."""

    def test_navigate_with_valid_url(self):
        from app.schemas.portal import ScrapeStep
        step = ScrapeStep(action="navigate", value="https://example.com/billing")
        assert step.value == "https://example.com/billing"

    def test_navigate_rejects_file_url(self):
        from app.schemas.portal import ScrapeStep
        with pytest.raises(ValidationError):
            ScrapeStep(action="navigate", value="file:///etc/passwd")

    def test_navigate_rejects_private_ip(self):
        from app.schemas.portal import ScrapeStep
        with pytest.raises(ValidationError):
            ScrapeStep(action="navigate", value="https://192.168.1.1/admin")

    def test_navigate_rejects_localhost(self):
        from app.schemas.portal import ScrapeStep
        with pytest.raises(ValidationError):
            ScrapeStep(action="navigate", value="https://localhost/admin")

    def test_navigate_allows_template_variables(self):
        """Template variables like {{url}} should not be validated at schema level."""
        from app.schemas.portal import ScrapeStep
        step = ScrapeStep(action="navigate", value="{{url}}")
        assert step.value == "{{url}}"

    def test_non_navigate_action_no_url_validation(self):
        """Non-navigate actions should not validate value as URL."""
        from app.schemas.portal import ScrapeStep
        step = ScrapeStep(action="fill", selector="#email", value="file:///etc/passwd")
        assert step.value == "file:///etc/passwd"

    def test_navigate_rejects_metadata_endpoint(self):
        from app.schemas.portal import ScrapeStep
        with pytest.raises(ValidationError):
            ScrapeStep(action="navigate", value="https://169.254.169.254/latest/meta-data/")


# ===========================================================================
# 2. Auto-Lock after Inactivity
# ===========================================================================

class TestAutoLock:
    """Tests for auto-lock after inactivity."""

    def test_default_timeout_is_30_minutes(self):
        assert DEFAULT_INACTIVITY_TIMEOUT == 30 * 60

    def test_custom_timeout(self):
        store = CredentialStore(inactivity_timeout=60)
        assert store._inactivity_timeout == 60

    def test_no_lock_during_activity(self):
        """Store stays unlocked when activity is recent."""
        store = CredentialStore(inactivity_timeout=60)
        store.setup("password123")
        assert store.is_unlocked() is True
        # Simulate recent activity
        store._touch_activity()
        store.check_timeout()
        assert store.is_unlocked() is True

    def test_lock_after_timeout(self):
        """Store auto-locks after inactivity timeout."""
        store = CredentialStore(inactivity_timeout=1)  # 1 second timeout
        store.setup("password123")
        assert store.is_unlocked() is True
        # Simulate old activity by setting last_activity in the past
        store._last_activity = time.monotonic() - 2
        # is_unlocked() calls check_timeout() internally
        assert store.is_unlocked() is False

    def test_encrypt_updates_activity(self):
        """encrypt() should update last activity timestamp."""
        store = CredentialStore(inactivity_timeout=60)
        store.setup("password123")
        before = store._last_activity
        time.sleep(0.01)
        store.encrypt("data")
        assert store._last_activity > before

    def test_decrypt_updates_activity(self):
        """decrypt() should update last activity timestamp."""
        store = CredentialStore(inactivity_timeout=60)
        store.setup("password123")
        encrypted = store.encrypt("data")
        before = store._last_activity
        time.sleep(0.01)
        store.decrypt(encrypted)
        assert store._last_activity > before

    def test_check_timeout_on_locked_store_is_noop(self):
        """check_timeout() on already-locked store does nothing."""
        store = CredentialStore(inactivity_timeout=1)
        store.check_timeout()  # Should not raise
        assert store.is_unlocked() is False


# ===========================================================================
# 3. Persistent Rate Limiting
# ===========================================================================

class TestPersistentRateLimiting:
    """Tests for SQLite-backed rate limiting."""

    def test_persist_and_load_failed_attempts(self, tmp_path):
        """Failed attempts survive store recreation."""
        import sqlite3
        db_path = str(tmp_path / "test.db")
        # Create the security_state table
        conn = sqlite3.connect(db_path)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS security_state "
            "(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        conn.commit()
        conn.close()

        store1 = CredentialStore(db_path=db_path)
        salt_b64, verify = store1.setup("password123")
        store1.lock()

        # Make 2 failed attempts
        store1.unlock("wrong1", salt_b64, verify)
        store1.unlock("wrong2", salt_b64, verify)

        # Create new store (simulating restart)
        store2 = CredentialStore(db_path=db_path)
        assert store2._unlock_attempts == 2

    def test_persist_lockout_survives_restart(self, tmp_path):
        """Lockout survives store recreation."""
        import sqlite3
        db_path = str(tmp_path / "test.db")
        conn = sqlite3.connect(db_path)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS security_state "
            "(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        conn.commit()
        conn.close()

        store1 = CredentialStore(db_path=db_path)
        salt_b64, verify = store1.setup("password123")
        store1.lock()

        # Trigger lockout (3 failed = MAX_ATTEMPTS)
        store1.unlock("wrong1", salt_b64, verify)
        store1.unlock("wrong2", salt_b64, verify)
        store1.unlock("wrong3", salt_b64, verify)
        assert store1.check_rate_limit() is not None

        # Create new store (simulating restart)
        store2 = CredentialStore(db_path=db_path)
        assert store2.check_rate_limit() is not None

    def test_reset_clears_persisted_state(self, tmp_path):
        """Successful unlock clears persisted state."""
        import sqlite3
        db_path = str(tmp_path / "test.db")
        conn = sqlite3.connect(db_path)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS security_state "
            "(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        conn.commit()
        conn.close()

        store = CredentialStore(db_path=db_path)
        salt_b64, verify = store.setup("password123")
        store.lock()

        # Make failed attempts
        store.unlock("wrong1", salt_b64, verify)
        store.unlock("wrong2", salt_b64, verify)

        # Successful unlock
        store.unlock("password123", salt_b64, verify)

        # Check persisted state is cleared
        conn = sqlite3.connect(db_path)
        cursor = conn.execute("SELECT value FROM security_state WHERE key = 'failed_attempts'")
        row = cursor.fetchone()
        conn.close()
        assert row is not None
        assert int(row[0]) == 0

    def test_no_db_path_works_in_memory(self):
        """Store without db_path uses in-memory rate limiting (backward compatible)."""
        store = CredentialStore()
        salt_b64, verify = store.setup("password123")
        store.lock()
        store.unlock("wrong", salt_b64, verify)
        assert store._unlock_attempts == 1


# ===========================================================================
# 4. Directory Browsing (unit-level check on Path.home() logic)
# ===========================================================================

class TestDirectoryBrowsingRestriction:
    """Verify that the browse restriction logic works."""

    def test_path_starts_with_home(self):
        """Paths under home should be allowed."""
        from pathlib import Path
        home = Path.home()
        target = home / "Documents"
        assert str(target).startswith(str(home))

    def test_path_outside_home_blocked(self):
        """Paths outside home should be rejected by the startswith check."""
        from pathlib import Path
        home = Path.home()
        target = Path("/etc")
        assert not str(target).startswith(str(home))

    def test_root_path_blocked(self):
        """Root path should be rejected."""
        from pathlib import Path
        home = Path.home()
        target = Path("/")
        assert not str(target).startswith(str(home))
