import base64
import logging
import os
import sqlite3
import time

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

logger = logging.getLogger(__name__)

VERIFY_PLAINTEXT = "EASYBTW_VERIFY"
PBKDF2_ITERATIONS = 600_000
SALT_LENGTH = 16
FALLBACK_PASSPHRASE = "EasyBTW-local-default"

# Rate limiting: max attempts before cooldown
MAX_ATTEMPTS = 3
COOLDOWN_SECONDS = 30

# Auto-lock: default inactivity timeout in seconds (30 minutes)
DEFAULT_INACTIVITY_TIMEOUT = 30 * 60


class CredentialStore:
    def __init__(self, inactivity_timeout: int = DEFAULT_INACTIVITY_TIMEOUT, db_path: str | None = None) -> None:
        self._fernet: Fernet | None = None
        self._unlock_attempts: int = 0
        self._lockout_until: float = 0
        self._last_activity: float = 0
        self._inactivity_timeout: int = inactivity_timeout
        self._db_path: str | None = db_path
        self._load_rate_limit_state()

    def is_unlocked(self) -> bool:
        if self._fernet is not None:
            self.check_timeout()
        return self._fernet is not None

    def _touch_activity(self) -> None:
        """Update the last activity timestamp."""
        self._last_activity = time.monotonic()

    def check_timeout(self) -> None:
        """Lock the store if inactivity timeout has been exceeded."""
        if self._fernet is None:
            return
        if self._last_activity > 0:
            elapsed = time.monotonic() - self._last_activity
            if elapsed >= self._inactivity_timeout:
                self.lock()

    def _derive_key(self, password: str, salt: bytes) -> bytes:
        """Derive a Fernet key from password + salt using PBKDF2."""
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=PBKDF2_ITERATIONS,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))

    def set_db_path(self, db_path: str) -> None:
        """Set the database path for persistent rate limiting."""
        self._db_path = db_path
        self._load_rate_limit_state()

    def _load_rate_limit_state(self) -> None:
        """Load rate limiting state from SQLite (if available)."""
        if not self._db_path:
            return
        try:
            conn = sqlite3.connect(self._db_path)
            try:
                cursor = conn.execute(
                    "SELECT value FROM security_state WHERE key = 'failed_attempts'"
                )
                row = cursor.fetchone()
                if row:
                    self._unlock_attempts = int(row[0])

                cursor = conn.execute(
                    "SELECT value FROM security_state WHERE key = 'locked_until'"
                )
                row = cursor.fetchone()
                if row:
                    locked_until_epoch = float(row[0])
                    now_epoch = time.time()
                    if locked_until_epoch > now_epoch:
                        # Convert remaining seconds to monotonic offset
                        self._lockout_until = time.monotonic() + (locked_until_epoch - now_epoch)
                    else:
                        self._lockout_until = 0
            finally:
                conn.close()
        except Exception:
            # Table may not exist yet; ignore
            pass

    def _persist_rate_limit_state(self) -> None:
        """Save rate limiting state to SQLite (if available)."""
        if not self._db_path:
            return
        try:
            conn = sqlite3.connect(self._db_path)
            try:
                # Calculate absolute epoch time for lockout
                if self._lockout_until > 0:
                    remaining = self._lockout_until - time.monotonic()
                    locked_until_epoch = str(time.time() + max(0, remaining))
                else:
                    locked_until_epoch = "0"

                conn.execute(
                    "INSERT INTO security_state (key, value) VALUES ('failed_attempts', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (str(self._unlock_attempts),),
                )
                conn.execute(
                    "INSERT INTO security_state (key, value) VALUES ('locked_until', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (locked_until_epoch,),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception as e:
            logger.warning("Failed to persist rate limit state: %s", e)

    def check_rate_limit(self) -> int | None:
        """Check if rate limited. Returns seconds to wait, or None if OK."""
        now = time.monotonic()
        if now < self._lockout_until:
            return int(self._lockout_until - now) + 1
        return None

    def _record_failed_attempt(self) -> None:
        self._unlock_attempts += 1
        if self._unlock_attempts >= MAX_ATTEMPTS:
            self._lockout_until = time.monotonic() + COOLDOWN_SECONDS
            self._unlock_attempts = 0
        self._persist_rate_limit_state()

    def _reset_attempts(self) -> None:
        self._unlock_attempts = 0
        self._lockout_until = 0
        self._persist_rate_limit_state()

    def setup(self, master_password: str) -> tuple[str, str]:
        """First-time setup. Returns (salt_b64, verify_encrypted) to store in DB."""
        salt = os.urandom(SALT_LENGTH)
        key = self._derive_key(master_password, salt)
        fernet = Fernet(key)
        verify_encrypted = fernet.encrypt(VERIFY_PLAINTEXT.encode("utf-8")).decode(
            "ascii"
        )
        salt_b64 = base64.b64encode(salt).decode("ascii")
        self._fernet = fernet
        self._reset_attempts()
        self._touch_activity()
        return salt_b64, verify_encrypted

    def unlock(self, master_password: str, salt_b64: str, verify_encrypted: str) -> bool:
        """Unlock with master password. Returns True if password is correct."""
        salt = base64.b64decode(salt_b64)
        key = self._derive_key(master_password, salt)
        fernet = Fernet(key)
        try:
            decrypted = fernet.decrypt(verify_encrypted.encode("ascii")).decode("utf-8")
            if decrypted == VERIFY_PLAINTEXT:
                self._fernet = fernet
                self._reset_attempts()
                self._touch_activity()
                return True
        except (InvalidToken, Exception):
            pass
        self._record_failed_attempt()
        return False

    def lock(self) -> None:
        """Lock the store, clear key from memory."""
        self._fernet = None

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a value. Returns base64 ciphertext."""
        if not self._fernet:
            raise RuntimeError("Credential store is locked")
        self._touch_activity()
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a value. Requires store to be unlocked."""
        if not self._fernet:
            raise RuntimeError("Credential store is locked")
        self._touch_activity()
        try:
            return self._fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
        except InvalidToken:
            raise RuntimeError("Failed to decrypt: invalid token or wrong key")

    def setup_without_password(self) -> tuple[str, str]:
        """Setup with fallback passphrase (no-password mode). Returns (salt_b64, verify_encrypted)."""
        return self.setup(FALLBACK_PASSPHRASE)

    def auto_unlock(self, salt_b64: str, verify_encrypted: str) -> bool:
        """Auto-unlock using fallback passphrase. Returns True if successful."""
        return self.unlock(FALLBACK_PASSPHRASE, salt_b64, verify_encrypted)

    def enable_password(
        self,
        new_password: str,
        salt_b64: str,
        verify_encrypted: str,
        encrypted_values: list[str],
    ) -> tuple[str, str, list[str]]:
        """Re-encrypt from fallback passphrase to a real password."""
        return self.change_master_password(
            FALLBACK_PASSPHRASE, new_password, salt_b64, verify_encrypted, encrypted_values
        )

    def disable_password(
        self,
        current_password: str,
        salt_b64: str,
        verify_encrypted: str,
        encrypted_values: list[str],
    ) -> tuple[str, str, list[str]]:
        """Re-encrypt from a real password to fallback passphrase."""
        return self.change_master_password(
            current_password, FALLBACK_PASSPHRASE, salt_b64, verify_encrypted, encrypted_values
        )

    def change_master_password(
        self,
        old_password: str,
        new_password: str,
        salt_b64: str,
        verify_encrypted: str,
        encrypted_values: list[str],
    ) -> tuple[str, str, list[str]]:
        """Change master password. Re-encrypts all values.

        Args:
            old_password: Current master password
            new_password: New master password
            salt_b64: Current salt
            verify_encrypted: Current verify string
            encrypted_values: All encrypted values to re-encrypt

        Returns:
            (new_salt_b64, new_verify_encrypted, re_encrypted_values)
        """
        # Verify old password
        old_salt = base64.b64decode(salt_b64)
        old_key = self._derive_key(old_password, old_salt)
        old_fernet = Fernet(old_key)
        try:
            decrypted_verify = old_fernet.decrypt(
                verify_encrypted.encode("ascii")
            ).decode("utf-8")
            if decrypted_verify != VERIFY_PLAINTEXT:
                raise RuntimeError("Old password is incorrect")
        except InvalidToken:
            raise RuntimeError("Old password is incorrect")

        # Decrypt all values with old key
        decrypted_values = []
        for val in encrypted_values:
            decrypted_values.append(
                old_fernet.decrypt(val.encode("ascii")).decode("utf-8")
            )

        # Generate new key
        new_salt = os.urandom(SALT_LENGTH)
        new_key = self._derive_key(new_password, new_salt)
        new_fernet = Fernet(new_key)

        # Re-encrypt everything
        new_verify = new_fernet.encrypt(VERIFY_PLAINTEXT.encode("utf-8")).decode(
            "ascii"
        )
        new_salt_b64 = base64.b64encode(new_salt).decode("ascii")
        re_encrypted = [
            new_fernet.encrypt(v.encode("utf-8")).decode("ascii")
            for v in decrypted_values
        ]

        # Update internal state
        self._fernet = new_fernet
        return new_salt_b64, new_verify, re_encrypted
