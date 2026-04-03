import logging
import os
from pathlib import Path

import aiosqlite

from app.config import config

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 4

SCHEMA_SQL = """
-- Applicatie-instellingen
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Email configuraties
CREATE TABLE IF NOT EXISTS email_configs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    imap_server TEXT NOT NULL,
    imap_port INTEGER NOT NULL DEFAULT 993,
    username TEXT NOT NULL,
    password_encrypted TEXT NOT NULL,
    folders TEXT NOT NULL DEFAULT 'INBOX',
    is_active INTEGER NOT NULL DEFAULT 1,
    last_scan_at TEXT,
    last_scan_uid TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Webportalen
CREATE TABLE IF NOT EXISTS portals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    login_url TEXT NOT NULL,
    username_encrypted TEXT NOT NULL,
    password_encrypted TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    last_scrape_at TEXT,
    last_scrape_status TEXT,
    scrape_interval_days INTEGER DEFAULT 30,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Scrape instructies per portal
CREATE TABLE IF NOT EXISTS scrape_instructions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portal_id INTEGER NOT NULL,
    step_order INTEGER NOT NULL,
    action TEXT NOT NULL,
    selector TEXT,
    value TEXT,
    description TEXT,
    timeout_ms INTEGER DEFAULT 30000,
    optional INTEGER DEFAULT 0,
    FOREIGN KEY (portal_id) REFERENCES portals(id) ON DELETE CASCADE
);

-- Opgehaalde facturen
CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,
    source_id INTEGER,
    supplier_name TEXT NOT NULL,
    invoice_date TEXT NOT NULL,
    original_filename TEXT,
    stored_filename TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    file_size_bytes INTEGER,
    file_hash TEXT,
    email_subject TEXT,
    email_from TEXT,
    email_uid TEXT,
    status TEXT NOT NULL DEFAULT 'processed',
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Security state (persistent rate limiting)
CREATE TABLE IF NOT EXISTS security_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Vaste lasten (jaarlijkse facturen)
CREATE TABLE IF NOT EXISTS fixed_costs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_name TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    valid_from TEXT NOT NULL,
    valid_to TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Indices
CREATE UNIQUE INDEX IF NOT EXISTS idx_invoices_email_uid
    ON invoices(source_type, source_id, email_uid)
    WHERE email_uid IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_invoices_date ON invoices(invoice_date DESC);

-- Scrape logs
CREATE TABLE IF NOT EXISTS scrape_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portal_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    status TEXT NOT NULL,
    steps_completed INTEGER DEFAULT 0,
    total_steps INTEGER,
    invoices_found INTEGER DEFAULT 0,
    error_message TEXT,
    screenshot_path TEXT,
    FOREIGN KEY (portal_id) REFERENCES portals(id) ON DELETE CASCADE
);
"""


async def get_db() -> aiosqlite.Connection:
    """Create a database connection. Used as FastAPI dependency."""
    db_path = config.db_path
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    try:
        yield db
    finally:
        await db.close()


async def init_db() -> None:
    """Initialize database: create tables and set permissions."""
    db_path = Path(config.db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Set directory permissions to 0700
    os.chmod(db_path.parent, 0o700)

    async with aiosqlite.connect(str(db_path)) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA foreign_keys=ON")
        await db.executescript(SCHEMA_SQL)

        # Migrations
        cursor = await db.execute(
            "SELECT value FROM settings WHERE key = 'db_version'"
        )
        row = await cursor.fetchone()
        current_version = int(row[0]) if row else 0

        if current_version < 2:
            # v2: add optional column to scrape_instructions
            col_cursor = await db.execute("PRAGMA table_info(scrape_instructions)")
            columns = [r[1] for r in await col_cursor.fetchall()]
            if "optional" not in columns:
                await db.execute(
                    "ALTER TABLE scrape_instructions ADD COLUMN optional INTEGER DEFAULT 0"
                )

        if current_version < 3:
            # v3: add file_hash column + unique index for deduplication
            col_cursor = await db.execute("PRAGMA table_info(invoices)")
            columns = [r[1] for r in await col_cursor.fetchall()]
            if "file_hash" not in columns:
                await db.execute(
                    "ALTER TABLE invoices ADD COLUMN file_hash TEXT"
                )
            # Create unique index (idempotent via IF NOT EXISTS in SCHEMA_SQL,
            # but we need it for existing DBs that ran CREATE TABLE before v3)
            await db.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_invoices_file_hash "
                "ON invoices(file_hash) WHERE file_hash IS NOT NULL"
            )
            # Backfill hashes for existing invoices
            from app.utils.file_hash import compute_file_hash

            cursor2 = await db.execute(
                "SELECT id, stored_path FROM invoices WHERE file_hash IS NULL"
            )
            rows = await cursor2.fetchall()
            for r in rows:
                stored = Path(r[1]) if r[1] else None
                if stored and stored.exists():
                    try:
                        fh = compute_file_hash(stored)
                        await db.execute(
                            "UPDATE invoices SET file_hash = ? WHERE id = ?",
                            (fh, r[0]),
                        )
                    except Exception as e:
                        logger.warning("Could not hash invoice %d: %s", r[0], e)

        if current_version < 4:
            # v4: add Yuki integration columns to invoices
            col_cursor = await db.execute("PRAGMA table_info(invoices)")
            columns = [r[1] for r in await col_cursor.fetchall()]
            if "yuki_doc_id" not in columns:
                await db.execute(
                    "ALTER TABLE invoices ADD COLUMN yuki_doc_id TEXT"
                )
            if "yuki_uploaded_at" not in columns:
                await db.execute(
                    "ALTER TABLE invoices ADD COLUMN yuki_uploaded_at TEXT"
                )

        # Set/update schema version
        await db.execute(
            "INSERT INTO settings (key, value) VALUES ('db_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(SCHEMA_VERSION),),
        )
        await db.commit()

    # Set database file permissions to 0600
    if db_path.exists():
        os.chmod(db_path, 0o600)


async def get_setting(db: aiosqlite.Connection, key: str) -> str | None:
    """Get a setting value by key."""
    cursor = await db.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = await cursor.fetchone()
    return row[0] if row else None


async def set_setting(db: aiosqlite.Connection, key: str, value: str) -> None:
    """Set a setting value (insert or update)."""
    await db.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    await db.commit()
