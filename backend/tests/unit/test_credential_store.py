"""
Unit tests voor de CredentialStore service.

Coverage doel: 95%

Getest tegen de echte API in app/services/credential_store.py:
  CredentialStore()
  .setup(master_password) -> (salt_b64, verify_encrypted)
  .unlock(master_password, salt_b64, verify_encrypted) -> bool
  .lock() -> None
  .is_unlocked() -> bool
  .encrypt(plaintext) -> str
  .decrypt(ciphertext) -> str
  .change_master_password(old_pw, new_pw, salt_b64, verify, encrypted_values)
      -> (new_salt_b64, new_verify, re_encrypted_values)
  .check_rate_limit() -> int | None
"""
import base64
import time

import pytest

from app.services.credential_store import (
    COOLDOWN_SECONDS,
    MAX_ATTEMPTS,
    PBKDF2_ITERATIONS,
    SALT_LENGTH,
    VERIFY_PLAINTEXT,
    CredentialStore,
)

MASTER_PW = "test-master-2026!"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_store_with_setup(password=MASTER_PW):
    """Maak een CredentialStore, voer setup uit, retourneer (store, salt, verify)."""
    store = CredentialStore()
    salt_b64, verify = store.setup(password)
    return store, salt_b64, verify


# ===========================================================================
# 1. SETUP & INITIALISATIE
# ===========================================================================

class TestSetup:
    """Tests voor eerste keer setup flow."""

    def test_setup_returns_salt_and_verify(self):
        """Setup retourneert een salt (base64) en een encrypted verify string."""
        store = CredentialStore()
        salt_b64, verify = store.setup(MASTER_PW)
        assert isinstance(salt_b64, str)
        assert isinstance(verify, str)
        # salt is base64-encoded en minimaal SALT_LENGTH bytes
        salt_bytes = base64.b64decode(salt_b64)
        assert len(salt_bytes) == SALT_LENGTH

    def test_setup_verify_does_not_contain_plaintext(self):
        """De verify string bevat NIET de plaintext verificatie-tekst."""
        store = CredentialStore()
        _, verify = store.setup(MASTER_PW)
        assert VERIFY_PLAINTEXT not in verify

    def test_setup_unlocks_store(self):
        """Na setup is de store automatisch ontgrendeld."""
        store = CredentialStore()
        store.setup(MASTER_PW)
        assert store.is_unlocked() is True

    def test_setup_generates_unique_salt(self):
        """Elke setup genereert een unieke random salt."""
        salts = set()
        for _ in range(10):
            store = CredentialStore()
            salt_b64, _ = store.setup(MASTER_PW)
            salts.add(salt_b64)
        assert len(salts) == 10


# ===========================================================================
# 2. UNLOCK / LOCK LIFECYCLE
# ===========================================================================

class TestUnlockLock:
    """Tests voor unlock/lock mechanisme."""

    def test_initial_state_is_locked(self):
        """Een nieuwe CredentialStore is vergrendeld."""
        store = CredentialStore()
        assert store.is_unlocked() is False

    def test_unlock_with_correct_password(self):
        """Unlock met correct master password slaagt."""
        store, salt, verify = make_store_with_setup()
        store.lock()
        result = store.unlock(MASTER_PW, salt, verify)
        assert result is True
        assert store.is_unlocked() is True

    def test_unlock_with_wrong_password(self):
        """Unlock met verkeerd password faalt."""
        store, salt, verify = make_store_with_setup()
        store.lock()
        result = store.unlock("verkeerd-wachtwoord", salt, verify)
        assert result is False
        assert store.is_unlocked() is False

    def test_lock_clears_state(self):
        """Lock zet de store terug naar vergrendeld."""
        store, _, _ = make_store_with_setup()
        assert store.is_unlocked() is True
        store.lock()
        assert store.is_unlocked() is False

    def test_lock_clears_fernet_key(self):
        """Na lock is de interne _fernet key None."""
        store, _, _ = make_store_with_setup()
        store.lock()
        assert store._fernet is None

    def test_encrypt_requires_unlock(self):
        """Encrypt zonder unlock gooit RuntimeError."""
        store, _, _ = make_store_with_setup()
        store.lock()
        with pytest.raises(RuntimeError, match="locked"):
            store.encrypt("data")

    def test_decrypt_requires_unlock(self):
        """Decrypt zonder unlock gooit RuntimeError."""
        store, _, _ = make_store_with_setup()
        store.lock()
        with pytest.raises(RuntimeError, match="locked"):
            store.decrypt("data")

    def test_unlock_after_lock_works(self):
        """Na lock kan opnieuw worden unlocked."""
        store, salt, verify = make_store_with_setup()
        store.lock()
        assert store.unlock(MASTER_PW, salt, verify) is True
        assert store.is_unlocked() is True

    def test_repeated_lock_unlock_cycle(self):
        """Meerdere lock/unlock cycles werken correct."""
        store, salt, verify = make_store_with_setup()
        for _ in range(5):
            encrypted = store.encrypt("test-data")
            store.lock()
            assert store.is_unlocked() is False
            store.unlock(MASTER_PW, salt, verify)
            assert store.decrypt(encrypted) == "test-data"


# ===========================================================================
# 3. RATE LIMITING
# ===========================================================================

class TestRateLimiting:
    """Tests voor brute-force bescherming."""

    def test_no_rate_limit_initially(self):
        """Geen rate limit bij een verse store."""
        store = CredentialStore()
        assert store.check_rate_limit() is None

    def test_rate_limit_after_max_attempts(self):
        """Na MAX_ATTEMPTS foute pogingen wordt rate limiting actief."""
        store, salt, verify = make_store_with_setup()
        store.lock()
        for _ in range(MAX_ATTEMPTS):
            store.unlock("fout-wachtwoord", salt, verify)
        wait = store.check_rate_limit()
        assert wait is not None
        assert wait > 0
        assert wait <= COOLDOWN_SECONDS + 1

    def test_correct_password_resets_attempts(self):
        """Correct password reset de teller."""
        store, salt, verify = make_store_with_setup()
        store.lock()
        # Doe 2 foute pogingen (net onder MAX_ATTEMPTS=3)
        for _ in range(MAX_ATTEMPTS - 1):
            store.unlock("fout", salt, verify)
        # Correct password
        store.unlock(MASTER_PW, salt, verify)
        # Na reset: nog steeds geen rate limit
        assert store.check_rate_limit() is None

    def test_unlock_succeeds_after_cooldown(self):
        """Na de cooldown periode kan weer worden ingelogd."""
        store, salt, verify = make_store_with_setup()
        store.lock()
        for _ in range(MAX_ATTEMPTS):
            store.unlock("fout", salt, verify)
        # Manipuleer de lockout timer om niet echt te hoeven wachten
        store._lockout_until = time.monotonic() - 1
        assert store.check_rate_limit() is None
        result = store.unlock(MASTER_PW, salt, verify)
        assert result is True


# ===========================================================================
# 4. ENCRYPT / DECRYPT
# ===========================================================================

class TestEncryptDecrypt:
    """Tests voor encrypt/decrypt functionaliteit."""

    def test_roundtrip(self, unlocked_store):
        """Encrypt gevolgd door decrypt geeft originele plaintext terug."""
        store, _, _ = unlocked_store
        plaintext = "mijn-geheim-wachtwoord"
        encrypted = store.encrypt(plaintext)
        assert store.decrypt(encrypted) == plaintext

    def test_encrypted_differs_from_plaintext(self, unlocked_store):
        """Encrypted tekst is niet gelijk aan de plaintext."""
        store, _, _ = unlocked_store
        plaintext = "test-password-123"
        encrypted = store.encrypt(plaintext)
        assert encrypted != plaintext

    def test_encrypt_returns_string(self, unlocked_store):
        """Encrypt retourneert een string (ASCII), geen bytes."""
        store, _, _ = unlocked_store
        result = store.encrypt("test")
        assert isinstance(result, str)

    def test_different_ciphertext_each_time(self, unlocked_store):
        """Fernet produceert bij elke encrypt een ander resultaat (random IV)."""
        store, _, _ = unlocked_store
        encrypted1 = store.encrypt("same")
        encrypted2 = store.encrypt("same")
        assert encrypted1 != encrypted2

    def test_decrypt_with_wrong_key_fails(self):
        """Decrypt met een store die een andere key heeft faalt."""
        store_a, _, _ = make_store_with_setup("password-A")
        encrypted = store_a.encrypt("secret")

        store_b, _, _ = make_store_with_setup("password-B")
        with pytest.raises(RuntimeError, match="invalid token|wrong key"):
            store_b.decrypt(encrypted)

    def test_empty_string_roundtrip(self, unlocked_store):
        """Lege string kan versleuteld en ontsleuteld worden."""
        store, _, _ = unlocked_store
        encrypted = store.encrypt("")
        assert store.decrypt(encrypted) == ""

    def test_unicode_roundtrip(self, unlocked_store):
        """Unicode tekst wordt correct verwerkt."""
        store, _, _ = unlocked_store
        texts = [
            "wachtwoord-met-\u00e9\u00fc\u00f6",
            "\u00df\u00e4\u00f1",
            "\u2603 snowman",
        ]
        for text in texts:
            encrypted = store.encrypt(text)
            assert store.decrypt(encrypted) == text

    def test_special_characters_roundtrip(self, unlocked_store):
        """Speciale tekens in wachtwoorden blijven intact."""
        store, _, _ = unlocked_store
        special_passwords = [
            "p@ss!w0rd&<>\"'%$#",
            "wachtwoord met spaties",
            "tab\there",
            "newline\nhere",
            "a" * 1000,
        ]
        for pw in special_passwords:
            encrypted = store.encrypt(pw)
            assert store.decrypt(encrypted) == pw, f"Failed for: {pw!r}"

    def test_decrypt_invalid_ciphertext(self, unlocked_store):
        """Decrypt van ongeldige ciphertext gooit RuntimeError."""
        store, _, _ = unlocked_store
        with pytest.raises(RuntimeError):
            store.decrypt("dit-is-geen-geldige-ciphertext")

    def test_decrypt_tampered_ciphertext(self, unlocked_store):
        """Decrypt van gemodificeerde ciphertext faalt (integriteitscheck)."""
        store, _, _ = unlocked_store
        encrypted = store.encrypt("original")
        # Fernet tokens zijn base64url-encoded. Wijzig een byte.
        raw = base64.urlsafe_b64decode(encrypted.encode("ascii"))
        tampered = bytearray(raw)
        tampered[-1] ^= 0xFF
        tampered_str = base64.urlsafe_b64encode(bytes(tampered)).decode("ascii")
        with pytest.raises(RuntimeError):
            store.decrypt(tampered_str)


# ===========================================================================
# 5. KEY AFLEIDING (PBKDF2)
# ===========================================================================

class TestKeyDerivation:
    """Tests voor PBKDF2 key afleiding."""

    def test_same_password_same_salt_gives_same_key(self):
        """Zelfde password + zelfde salt = data leesbaar na re-unlock."""
        store, salt, verify = make_store_with_setup()
        encrypted = store.encrypt("test-data")
        store.lock()
        store.unlock(MASTER_PW, salt, verify)
        assert store.decrypt(encrypted) == "test-data"

    def test_different_password_cannot_unlock(self):
        """Ander password kan niet ontgrendelen met dezelfde salt/verify."""
        store, salt, verify = make_store_with_setup()
        store.lock()
        result = store.unlock("ander-wachtwoord", salt, verify)
        assert result is False

    def test_pbkdf2_uses_correct_iterations(self):
        """Verify dat de constante juist is ingesteld."""
        assert PBKDF2_ITERATIONS == 600_000

    def test_derive_key_is_deterministic(self):
        """Dezelfde password + salt levert dezelfde key op."""
        store = CredentialStore()
        salt = b"0123456789abcdef"
        key1 = store._derive_key("password", salt)
        key2 = store._derive_key("password", salt)
        assert key1 == key2

    def test_derive_key_differs_with_different_salt(self):
        """Verschillende salt levert een andere key op."""
        store = CredentialStore()
        key1 = store._derive_key("password", b"salt_a__________")
        key2 = store._derive_key("password", b"salt_b__________")
        assert key1 != key2


# ===========================================================================
# 6. CHANGE MASTER PASSWORD
# ===========================================================================

class TestChangeMasterPassword:
    """Tests voor het wijzigen van het master password."""

    def test_change_returns_new_salt_and_verify(self):
        """change_master_password retourneert nieuwe salt, verify, en re-encrypted values."""
        store, salt, verify = make_store_with_setup()
        new_salt, new_verify, re_encrypted = store.change_master_password(
            MASTER_PW, "nieuw-wachtwoord", salt, verify, []
        )
        assert isinstance(new_salt, str)
        assert isinstance(new_verify, str)
        assert isinstance(re_encrypted, list)
        assert new_salt != salt  # Nieuwe salt

    def test_change_and_unlock_with_new_password(self):
        """Na wijziging kan met het nieuwe password worden ontgrendeld."""
        store, salt, verify = make_store_with_setup()
        new_salt, new_verify, _ = store.change_master_password(
            MASTER_PW, "nieuw-pw", salt, verify, []
        )
        store.lock()
        assert store.unlock("nieuw-pw", new_salt, new_verify) is True

    def test_old_password_no_longer_works(self):
        """Na wijziging werkt het oude password niet meer."""
        store, salt, verify = make_store_with_setup()
        new_salt, new_verify, _ = store.change_master_password(
            MASTER_PW, "nieuw-pw", salt, verify, []
        )
        store.lock()
        assert store.unlock(MASTER_PW, new_salt, new_verify) is False

    def test_wrong_old_password_raises_error(self):
        """change_master_password met fout oud password gooit RuntimeError."""
        store, salt, verify = make_store_with_setup()
        with pytest.raises(RuntimeError, match="incorrect"):
            store.change_master_password(
                "verkeerd", "nieuw-pw", salt, verify, []
            )

    def test_reencrypts_values(self):
        """Encrypted values worden correct herversleuteld."""
        store, salt, verify = make_store_with_setup()
        val1 = store.encrypt("user@test.com")
        val2 = store.encrypt("secret-pass")
        new_salt, new_verify, re_encrypted = store.change_master_password(
            MASTER_PW, "nieuw-pw", salt, verify, [val1, val2]
        )
        assert len(re_encrypted) == 2
        # De herversleutelde waarden zijn anders dan de originele
        assert re_encrypted[0] != val1
        assert re_encrypted[1] != val2
        # Maar decrypten met de nieuwe key geeft de originele plaintext
        assert store.decrypt(re_encrypted[0]) == "user@test.com"
        assert store.decrypt(re_encrypted[1]) == "secret-pass"

    def test_reencrypted_values_not_readable_with_old_key(self):
        """Herversleutelde waarden zijn niet leesbaar met de oude key."""
        old_store, salt, verify = make_store_with_setup()
        val = old_store.encrypt("secret")

        new_salt, new_verify, re_encrypted = old_store.change_master_password(
            MASTER_PW, "nieuw-pw", salt, verify, [val]
        )
        # Maak een store met het OUDE password - die kan de nieuwe data niet lezen
        check_store = CredentialStore()
        check_store.setup(MASTER_PW)
        with pytest.raises(RuntimeError):
            check_store.decrypt(re_encrypted[0])

    def test_change_generates_new_salt(self):
        """Bij password wijziging wordt een nieuwe salt gegenereerd."""
        store, salt, verify = make_store_with_setup()
        new_salt, _, _ = store.change_master_password(
            MASTER_PW, "nieuw-pw", salt, verify, []
        )
        assert new_salt != salt


# ===========================================================================
# 7. SECURITY TESTS
# ===========================================================================

class TestSecurity:
    """Security-gerelateerde tests voor de credential store."""

    def test_verify_plaintext_not_in_output(self):
        """VERIFY_PLAINTEXT komt niet voor in de encrypted verify string."""
        store = CredentialStore()
        _, verify = store.setup(MASTER_PW)
        assert VERIFY_PLAINTEXT not in verify

    def test_encrypted_data_not_plaintext(self, unlocked_store):
        """Encrypted data bevat de plaintext niet."""
        store, _, _ = unlocked_store
        secret = "SuperGeheimWachtwoord2026!"
        encrypted = store.encrypt(secret)
        assert secret not in encrypted

    def test_lock_clears_fernet(self, unlocked_store):
        """Na lock is _fernet None."""
        store, _, _ = unlocked_store
        assert store._fernet is not None
        store.lock()
        assert store._fernet is None


# ===========================================================================
# 8. EDGE CASES
# ===========================================================================

class TestEdgeCases:
    """Edge cases voor de credential store."""

    def test_very_long_master_password(self):
        """Zeer lang master password werkt correct."""
        long_pw = "a" * 10_000
        store, salt, verify = make_store_with_setup(long_pw)
        store.lock()
        assert store.unlock(long_pw, salt, verify) is True

    def test_unicode_master_password(self):
        """Unicode master password werkt correct."""
        pw = "w\u00e4chtw\u00f6\u00f6rd-\u00fc"
        store, salt, verify = make_store_with_setup(pw)
        store.lock()
        assert store.unlock(pw, salt, verify) is True

    def test_encrypt_large_data(self, unlocked_store):
        """Grote data (100KB) kan versleuteld worden."""
        store, _, _ = unlocked_store
        large = "x" * 100_000
        encrypted = store.encrypt(large)
        assert store.decrypt(encrypted) == large

    def test_many_sequential_encrypt_calls(self, unlocked_store):
        """100 opeenvolgende encrypt/decrypt calls werken correct."""
        store, _, _ = unlocked_store
        for i in range(100):
            encrypted = store.encrypt(f"value-{i}")
            assert store.decrypt(encrypted) == f"value-{i}"

    def test_whitespace_only_password(self):
        """Master password bestaande uit alleen spaties werkt."""
        store, salt, verify = make_store_with_setup("   ")
        store.lock()
        assert store.unlock("   ", salt, verify) is True
        assert store.unlock("  ", salt, verify) is False
