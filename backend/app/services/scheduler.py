import asyncio
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import aiosqlite
from apscheduler.schedulers.asyncio import AsyncIOScheduler

logger = logging.getLogger(__name__)


class ScanScheduler:
    def __init__(self) -> None:
        self.scheduler = AsyncIOScheduler()
        self._app = None

    def init_app(self, app) -> None:
        """Store reference to FastAPI app for accessing state."""
        self._app = app

    def start(self, email_interval_minutes: int = 30, portal_check_interval_minutes: int = 60) -> None:
        """Start the scheduler with configured intervals."""
        self.scheduler.add_job(
            self._scan_all_emails,
            "interval",
            minutes=email_interval_minutes,
            id="email_scan",
            replace_existing=True,
        )
        self.scheduler.add_job(
            self._check_portal_scrapes,
            "interval",
            minutes=portal_check_interval_minutes,
            id="portal_check",
            replace_existing=True,
        )
        self.scheduler.start()
        logger.info(
            "Scheduler started: email scan every %d min, portal check every %d min",
            email_interval_minutes, portal_check_interval_minutes,
        )

    def pause(self) -> None:
        self.scheduler.pause()

    def resume(self) -> None:
        self.scheduler.resume()

    def stop(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def get_status(self) -> dict:
        """Get scheduler status and job info."""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "next_run": str(job.next_run_time) if job.next_run_time else None,
            })
        return {
            "running": self.scheduler.running,
            "paused": self.scheduler.state == 2,  # STATE_PAUSED
            "jobs": jobs,
        }

    async def _scan_all_emails(self) -> None:
        """Background task: scan all active email configs."""
        if not self._app:
            return

        credential_store = self._app.state.credential_store
        if not credential_store.is_unlocked():
            logger.debug("Skipping email scan: credential store is locked")
            return

        from app.database import get_setting
        from app.services.email_scanner import EmailScanner

        db_path = self._app.state.db_path
        async with aiosqlite.connect(db_path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys=ON")

            storage_path_str = await get_setting(db, "storage_path")
            if not storage_path_str:
                return

            organize_by = await get_setting(db, "organize_by") or "none"
            storage_path = Path(storage_path_str)

            scan_date_from = await get_setting(db, "scan_date_from")
            scan_date_to = await get_setting(db, "scan_date_to")

            cursor = await db.execute(
                "SELECT * FROM email_configs WHERE is_active = 1"
            )
            configs = await cursor.fetchall()

            # Load excluded suppliers
            excl_raw = await get_setting(db, "excluded_suppliers")
            excluded: list[str] = []
            if excl_raw:
                try:
                    excluded = json.loads(excl_raw)
                except (json.JSONDecodeError, TypeError):
                    pass

            for config in configs:
                try:
                    password = credential_store.decrypt(config["password_encrypted"])
                    scanner = EmailScanner(
                        config["imap_server"], config["imap_port"],
                        config["username"], password,
                    )
                    scanner.connect()
                    folders = [f.strip() for f in config["folders"].split(",")]
                    results = scanner.scan_for_invoices(
                        folders=folders,
                        since_uid=config["last_scan_uid"],
                        storage_path=storage_path,
                        organize_by=organize_by,
                        source_id=config["id"],
                        date_from=scan_date_from,
                        date_to=scan_date_to,
                    )
                    scanner.disconnect()

                    latest_uid = config["last_scan_uid"]
                    for inv in results:
                        if inv["supplier_name"] in excluded:
                            try:
                                stored = Path(inv["stored_path"])
                                if stored.exists():
                                    stored.unlink()
                            except OSError:
                                pass
                            if inv.get("email_uid"):
                                latest_uid = inv["email_uid"]
                            continue
                        cursor = await db.execute(
                            "SELECT id FROM invoices WHERE source_type = ? AND source_id = ? AND email_uid = ?",
                            (inv["source_type"], inv["source_id"], inv["email_uid"]),
                        )
                        if await cursor.fetchone():
                            continue
                        file_hash = inv.get("file_hash")
                        if file_hash:
                            dup = await db.execute(
                                "SELECT id FROM invoices WHERE file_hash = ?", (file_hash,)
                            )
                            if await dup.fetchone():
                                continue
                        await db.execute(
                            "INSERT INTO invoices (source_type, source_id, supplier_name, "
                            "invoice_date, original_filename, stored_filename, stored_path, "
                            "file_size_bytes, file_hash, email_subject, email_from, email_uid, status) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                inv["source_type"], inv["source_id"], inv["supplier_name"],
                                inv["invoice_date"], inv["original_filename"],
                                inv["stored_filename"], inv["stored_path"],
                                inv["file_size_bytes"], file_hash, inv["email_subject"],
                                inv["email_from"], inv["email_uid"], inv["status"],
                            ),
                        )
                        if inv.get("email_uid"):
                            latest_uid = inv["email_uid"]

                    await db.execute(
                        "UPDATE email_configs SET last_scan_at = datetime('now'), "
                        "last_scan_uid = ?, updated_at = datetime('now') WHERE id = ?",
                        (latest_uid, config["id"]),
                    )
                    await db.commit()
                    logger.info(
                        "Email scan for '%s': %d invoices found",
                        config["name"], len(results),
                    )
                except Exception as e:
                    logger.error("Email scan failed for '%s': %s", config["name"], e)

    async def _check_portal_scrapes(self) -> None:
        """Background task: check if any portals need scraping."""
        if not self._app:
            return

        credential_store = self._app.state.credential_store
        if not credential_store.is_unlocked():
            return

        from app.database import get_setting

        db_path = self._app.state.db_path
        async with aiosqlite.connect(db_path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys=ON")

            storage_path_str = await get_setting(db, "storage_path")
            if not storage_path_str:
                return

            organize_by = await get_setting(db, "organize_by") or "none"
            storage_path = Path(storage_path_str)

            # Load excluded suppliers
            excl_raw2 = await get_setting(db, "excluded_suppliers")
            excluded_portal: list[str] = []
            if excl_raw2:
                try:
                    excluded_portal = json.loads(excl_raw2)
                except (json.JSONDecodeError, TypeError):
                    pass

            cursor = await db.execute(
                "SELECT * FROM portals WHERE is_active = 1"
            )
            portals = await cursor.fetchall()

            now = datetime.utcnow()
            for portal in portals:
                # Check if scrape is due
                last_scrape = portal["last_scrape_at"]
                interval_days = portal["scrape_interval_days"] or 30

                if last_scrape:
                    last_dt = datetime.fromisoformat(last_scrape)
                    if now - last_dt < timedelta(days=interval_days):
                        continue

                # Get instructions
                cursor = await db.execute(
                    "SELECT action, selector, value, description, timeout_ms, optional "
                    "FROM scrape_instructions WHERE portal_id = ? ORDER BY step_order",
                    (portal["id"],),
                )
                instructions = [dict(row) for row in await cursor.fetchall()]
                if not instructions:
                    continue

                credentials = {
                    "email": credential_store.decrypt(portal["username_encrypted"]),
                    "username": credential_store.decrypt(portal["username_encrypted"]),
                    "password": credential_store.decrypt(portal["password_encrypted"]),
                }

                # Get captcha API key if configured
                captcha_api_key_enc = await get_setting(db, "captcha_api_key")
                captcha_api_key = None
                if captcha_api_key_enc:
                    try:
                        captcha_api_key = credential_store.decrypt(captcha_api_key_enc)
                    except Exception:
                        pass

                scraper = self._app.state.portal_scraper
                try:
                    result = await asyncio.wait_for(
                        scraper.scrape_portal(
                            instructions=instructions,
                            credentials=credentials,
                            storage_path=storage_path,
                            portal_name=portal["name"],
                            organize_by=organize_by,
                            portal_id=portal["id"],
                            captcha_api_key=captcha_api_key,
                        ),
                        timeout=300,  # 5 minute max per portal
                    )

                    for inv in result.get("invoices", []):
                        if inv["supplier_name"] in excluded_portal:
                            try:
                                stored = Path(inv["stored_path"])
                                if stored.exists():
                                    stored.unlink()
                            except OSError:
                                pass
                            continue
                        file_hash = inv.get("file_hash")
                        if file_hash:
                            dup = await db.execute(
                                "SELECT id FROM invoices WHERE file_hash = ?", (file_hash,)
                            )
                            if await dup.fetchone():
                                logger.info(
                                    "Duplicate skipped for portal '%s': hash=%s",
                                    portal["name"], file_hash[:16],
                                )
                                continue
                        await db.execute(
                            "INSERT INTO invoices (source_type, source_id, supplier_name, "
                            "invoice_date, original_filename, stored_filename, stored_path, "
                            "file_size_bytes, file_hash, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                inv["source_type"], inv["source_id"], inv["supplier_name"],
                                inv["invoice_date"], inv.get("original_filename"),
                                inv["stored_filename"], inv["stored_path"],
                                inv.get("file_size_bytes"), file_hash, inv["status"],
                            ),
                        )

                    await db.execute(
                        "UPDATE portals SET last_scrape_at = datetime('now'), "
                        "last_scrape_status = ?, updated_at = datetime('now') WHERE id = ?",
                        (result["status"], portal["id"]),
                    )
                    await db.commit()
                    logger.info(
                        "Portal scrape '%s': %s (%d invoices)",
                        portal["name"], result["status"], result["invoices_found"],
                    )
                except asyncio.TimeoutError:
                    logger.error("Portal scrape timed out for '%s' (5 min limit)", portal["name"])
                    await db.execute(
                        "UPDATE portals SET last_scrape_at = datetime('now'), "
                        "last_scrape_status = 'error', updated_at = datetime('now') WHERE id = ?",
                        (portal["id"],),
                    )
                    await db.commit()
                except Exception as e:
                    logger.error("Portal scrape failed for '%s': %s", portal["name"], e)
