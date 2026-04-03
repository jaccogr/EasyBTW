# EasyBTW Backend Architectuurplan

## 1. FastAPI Applicatiestructuur

### Entry Point (`backend/app/main.py`)

```python
# FastAPI app met lifespan voor startup/shutdown
# - Startup: database initialiseren, Playwright browser starten
# - Shutdown: browser sluiten, connecties opruimen
```

**Middleware:**
- `CORSMiddleware` - frontend op localhost:5173 toestaan
- Custom `MasterPasswordMiddleware` - controleert of master password is ontgrendeld voor beveiligde endpoints (credential-gerelateerde routes)

**Error Handling:**
- Globale exception handler die alle errors naar JSON format converteert
- Custom exceptions: `CredentialError`, `EmailConnectionError`, `ScraperError`, `InvoiceProcessingError`
- HTTP status codes: 400 (validatie), 401 (master password niet ontgrendeld), 404 (niet gevonden), 500 (interne fout)

**Applicatie lifecycle:**
```
Startup:
  1. SQLite database aanmaken/migreren indien nodig
  2. Configuratie laden uit database
  3. Background scheduler starten (APScheduler) voor periodieke email scans

Shutdown:
  1. Actieve scrape-taken annuleren
  2. Database connectie sluiten
  3. Playwright browser afsluiten
```

### Projectstructuur (definitief)

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app, lifespan, middleware
│   ├── config.py                # Pydantic Settings, env vars
│   ├── database.py              # SQLite connectie, migraties
│   ├── exceptions.py            # Custom exception classes
│   ├── dependencies.py          # FastAPI dependencies (db session, auth)
│   ├── models/
│   │   ├── __init__.py
│   │   ├── invoice.py           # Invoice SQLite model
│   │   ├── portal.py            # Portal + scrape_instructions model
│   │   ├── email_config.py      # Email configuratie model
│   │   └── settings.py          # App settings model
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── invoice.py           # Pydantic request/response schemas
│   │   ├── portal.py
│   │   ├── email_config.py
│   │   └── settings.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── email_scanner.py     # IMAP scanning service
│   │   ├── pdf_processor.py     # PDF metadata extractie
│   │   ├── portal_scraper.py    # Playwright scraper engine
│   │   ├── credential_store.py  # Fernet encryption service
│   │   └── scheduler.py         # APScheduler voor achtergrondtaken
│   ├── api/
│   │   ├── __init__.py
│   │   ├── router.py            # Hoofd-router die alle sub-routers bundelt
│   │   ├── invoices.py          # /api/invoices/*
│   │   ├── portals.py           # /api/portals/*
│   │   ├── email_config.py      # /api/email/*
│   │   ├── settings.py          # /api/settings/*
│   │   ├── auth.py              # /api/auth/* (master password)
│   │   └── scraper.py           # /api/scraper/* (handmatige triggers)
│   └── utils/
│       ├── __init__.py
│       └── filename.py          # YYYYMMDD Leverancier.pdf logica
├── requirements.txt
├── alembic.ini                  # (optioneel, voor toekomstige migraties)
└── tests/
    ├── __init__.py
    ├── test_email_scanner.py
    ├── test_pdf_processor.py
    ├── test_portal_scraper.py
    ├── test_credential_store.py
    └── test_api/
        ├── test_invoices.py
        ├── test_portals.py
        └── test_settings.py
```

---

## 2. IMAP Email Scanner

### Service: `email_scanner.py`

**Verbinding:**
- `imaplib.IMAP4_SSL` voor beveiligde verbinding
- Configureerbare IMAP server, poort, gebruikersnaam, wachtwoord (encrypted opgeslagen)
- Ondersteuning voor Gmail (App Password), Outlook, en generieke IMAP servers

**Factuur-detectie zoekwoorden:**

| Taal | Zoekwoorden |
|------|-------------|
| NL   | factuur, nota, betaling, betalingsbewijs, rekening, factuur bijgevoegd |
| EN   | invoice, receipt, payment, billing, statement, invoice attached |

**Detectie-logica:**
```
1. Verbind met IMAP server
2. Selecteer INBOX (+ configureerbare extra mappen)
3. Zoek emails sinds laatste scan-datum (opgeslagen in database)
4. Voor elke email:
   a. Check onderwerp op zoekwoorden (case-insensitive)
   b. Check afzender tegen bekende factuur-afzenders (optioneel)
   c. Check of er PDF-bijlagen zijn
   d. Als match: extraheer PDF-bijlagen
5. Per PDF-bijlage:
   a. Stuur door naar PDF Processor voor metadata
   b. Sla op met gestandaardiseerde naam
   c. Maak invoice-record in database
6. Update laatste scan-datum
```

**Email parsing:**
- `email.message_from_bytes()` voor MIME parsing
- Bijlagen filteren op `Content-Type: application/pdf` en `.pdf` extensie
- Ondersteuning voor multipart/mixed en multipart/alternative
- Base64 decoding van bijlagen

**Configuratie opties:**
- IMAP server + poort
- Gebruikersnaam + wachtwoord (encrypted)
- Te scannen mappen (default: INBOX)
- Scan-interval (default: elke 30 minuten)
- Zoekwoorden uitbreidbaar door gebruiker

---

## 3. PDF Processor

### Service: `pdf_processor.py`

**Metadata extractie met pdfplumber:**
```
1. Open PDF met pdfplumber
2. Lees tekst van eerste 2 pagina's
3. Extraheer:
   a. Datum: zoek patronen zoals DD-MM-YYYY, DD/MM/YYYY, YYYY-MM-DD,
      "January 15, 2026", "15 januari 2026", etc.
   b. Leverancier: zoek bekende bedrijfsnamen, of gebruik eerste regel
      van het document / header informatie
4. Als datum niet gevonden: gebruik email-datum als fallback
5. Als leverancier niet gevonden: gebruik email-afzender als fallback
```

**Datum-patronen (regex):**
```python
DATE_PATTERNS = [
    r'\d{2}[-/]\d{2}[-/]\d{4}',     # DD-MM-YYYY of DD/MM/YYYY
    r'\d{4}[-/]\d{2}[-/]\d{2}',     # YYYY-MM-DD
    r'\d{1,2}\s+\w+\s+\d{4}',       # 15 januari 2026 / January 15, 2026
]
```

**Bestandsnaamgeving (`utils/filename.py`):**
```
Format: YYYYMMDD Leverancier.pdf
Voorbeelden:
  - 20260103 Bol.com.pdf
  - 20260115 Anthropic.pdf
  - 20260201 KPN.pdf

Regels:
  - Datum in YYYYMMDD formaat
  - Spatie als scheidingsteken
  - Leveranciernaam: eerste letter hoofdletter, speciale tekens behouden
  - Bij duplicaat: YYYYMMDD Leverancier (2).pdf
  - Ongeldige bestandsnaamtekens verwijderen
```

**Opslaglocatie:**
- Configureerbare basismap (door gebruiker ingesteld)
- Optioneel: submappen per jaar of per leverancier (instelbaar)

---

## 4. Portal Scraper Framework

### Service: `portal_scraper.py`

**Architectuur:** Playwright-based scraper met een configureerbaar instructie-systeem. De gebruiker definieert per portal een reeks stappen in een eenvoudig JSON-formaat.

**Scrape Instructie Format:**

```json
{
  "portal_name": "Anthropic",
  "login_url": "https://console.anthropic.com/login",
  "steps": [
    {
      "action": "fill",
      "selector": "input[name='email']",
      "value": "{{email}}"
    },
    {
      "action": "fill",
      "selector": "input[name='password']",
      "value": "{{password}}"
    },
    {
      "action": "click",
      "selector": "button[type='submit']"
    },
    {
      "action": "wait",
      "seconds": 3
    },
    {
      "action": "navigate",
      "url": "https://console.anthropic.com/settings/billing"
    },
    {
      "action": "click",
      "selector": "text=Invoices"
    },
    {
      "action": "download_pdf",
      "selector": "a[href*='invoice']",
      "description": "Download alle factuur-links"
    }
  ]
}
```

**Ondersteunde acties:**

| Actie | Parameters | Beschrijving |
|-------|-----------|-------------|
| `fill` | selector, value | Vul een invoerveld in. `value` kan `{{email}}`, `{{password}}`, of `{{username}}` bevatten (worden vervangen door opgeslagen credentials) |
| `click` | selector | Klik op een element |
| `wait` | seconds | Wacht een aantal seconden |
| `wait_for` | selector | Wacht tot een element zichtbaar is |
| `navigate` | url | Navigeer naar een URL |
| `download_pdf` | selector | Download een PDF via link. Kan meerdere matches opleveren |
| `download_all_pdfs` | selector | Download alle PDFs die matchen op de selector |
| `screenshot` | filename | Debug: maak screenshot van huidige pagina |

**Template variabelen:**
- `{{email}}` - opgeslagen email/gebruikersnaam
- `{{password}}` - opgeslagen wachtwoord (decrypted at runtime)
- `{{username}}` - alternatief voor email
- `{{today}}` - huidige datum
- `{{year}}` - huidig jaar

**Scraper Engine:**
```
1. Start Playwright browser (chromium, headless)
2. Laad portal configuratie + credentials (decrypt)
3. Voer stappen sequentieel uit
4. Bij download_pdf:
   a. Onderschep download event
   b. Sla PDF tijdelijk op
   c. Stuur door naar PDF Processor
   d. Hernoem en verplaats naar definitieve locatie
5. Log resultaat in database (succes/fout per stap)
6. Sluit browser context
```

**Foutafhandeling:**
- Timeout per stap (default: 30 seconden)
- Retry-logica: maximaal 2 retries per stap
- Bij fout: screenshot maken voor debugging, opslaan in `data/debug/`
- Gedetailleerde logging per stap

---

## 5. Credential Store

### Service: `credential_store.py`

**Encryptie: Fernet (symmetrisch)**

```
Werkwijze:
1. Gebruiker stelt master password in bij eerste gebruik
2. Van master password wordt een Fernet key afgeleid via PBKDF2:
   - salt: random 16 bytes (opgeslagen in database)
   - iterations: 600_000
   - key: base64(PBKDF2(master_password, salt, iterations, dklen=32))
3. Alle credentials worden encrypted met deze Fernet key
4. Bij opstarten: gebruiker voert master password in
5. Key wordt in-memory gehouden (nooit op schijf)
6. Bij app-afsluiting: key wordt gewist uit geheugen
```

**API:**
```python
class CredentialStore:
    def unlock(master_password: str) -> bool
        """Ontgrendel de store met master password. Retourneert True als geldig."""

    def lock() -> None
        """Vergrendel de store, wis key uit geheugen."""

    def is_unlocked() -> bool
        """Check of store ontgrendeld is."""

    def encrypt(plaintext: str) -> str
        """Encrypt een waarde. Retourneert base64 ciphertext."""

    def decrypt(ciphertext: str) -> str
        """Decrypt een waarde. Vereist dat store ontgrendeld is."""

    def change_master_password(old_password: str, new_password: str) -> bool
        """Wijzig master password. Herencrypt alle opgeslagen credentials."""

    def setup(master_password: str) -> None
        """Eerste keer setup: genereer salt, sla verificatie-hash op."""
```

**Verificatie:**
- Bij setup: encrypt een bekende string ("EASYBTW_VERIFY") en sla op
- Bij unlock: decrypt verificatie-string en vergelijk
- Dit voorkomt dat een verkeerd master password stille decryptie-fouten veroorzaakt

---

## 6. SQLite Database Schema

### Bestand: `database.py`

Database locatie: `data/easybtw.db`

```sql
-- Applicatie-instellingen
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
-- Initieel: storage_path, scan_interval, master_password_salt,
--           master_password_verify, language (nl/en)

-- Email configuraties (meerdere accounts mogelijk)
CREATE TABLE email_configs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,                    -- Weergavenaam (bijv. "Zakelijk Gmail")
    imap_server TEXT NOT NULL,             -- bijv. "imap.gmail.com"
    imap_port INTEGER NOT NULL DEFAULT 993,
    username TEXT NOT NULL,                -- Email adres
    password_encrypted TEXT NOT NULL,      -- Fernet encrypted
    folders TEXT NOT NULL DEFAULT 'INBOX', -- Comma-separated mappen
    is_active INTEGER NOT NULL DEFAULT 1,  -- Aan/uit
    last_scan_at TEXT,                     -- ISO 8601 timestamp
    last_scan_uid TEXT,                    -- Laatste gescande email UID
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Webportalen
CREATE TABLE portals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,                    -- Leveranciersnaam
    login_url TEXT NOT NULL,
    username_encrypted TEXT NOT NULL,       -- Fernet encrypted
    password_encrypted TEXT NOT NULL,       -- Fernet encrypted
    is_active INTEGER NOT NULL DEFAULT 1,
    last_scrape_at TEXT,
    last_scrape_status TEXT,               -- 'success', 'error', 'running'
    scrape_interval_days INTEGER DEFAULT 30,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Scrape instructies per portal
CREATE TABLE scrape_instructions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portal_id INTEGER NOT NULL,
    step_order INTEGER NOT NULL,           -- Volgorde van uitvoering
    action TEXT NOT NULL,                  -- 'fill', 'click', 'wait', etc.
    selector TEXT,                         -- CSS selector
    value TEXT,                            -- Waarde (kan template vars bevatten)
    description TEXT,                      -- Gebruikersvriendelijke beschrijving
    timeout_ms INTEGER DEFAULT 30000,
    FOREIGN KEY (portal_id) REFERENCES portals(id) ON DELETE CASCADE
);

-- Opgehaalde facturen
CREATE TABLE invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,             -- 'email' of 'portal'
    source_id INTEGER,                     -- FK naar email_configs.id of portals.id
    supplier_name TEXT NOT NULL,
    invoice_date TEXT NOT NULL,            -- YYYY-MM-DD
    original_filename TEXT,                -- Oorspronkelijke bestandsnaam
    stored_filename TEXT NOT NULL,          -- YYYYMMDD Leverancier.pdf
    stored_path TEXT NOT NULL,             -- Volledig pad naar bestand
    file_size_bytes INTEGER,
    email_subject TEXT,                    -- Alleen bij email-bron
    email_from TEXT,                       -- Alleen bij email-bron
    email_uid TEXT,                        -- IMAP UID (voorkomt duplicaten)
    status TEXT NOT NULL DEFAULT 'processed', -- 'processed', 'error', 'duplicate'
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Index voor snelle duplicate check
CREATE UNIQUE INDEX idx_invoices_email_uid
    ON invoices(source_type, source_id, email_uid)
    WHERE email_uid IS NOT NULL;

-- Index voor datum-gebaseerde queries
CREATE INDEX idx_invoices_date ON invoices(invoice_date DESC);

-- Scrape logs voor debugging
CREATE TABLE scrape_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portal_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    status TEXT NOT NULL,                  -- 'running', 'success', 'error'
    steps_completed INTEGER DEFAULT 0,
    total_steps INTEGER,
    invoices_found INTEGER DEFAULT 0,
    error_message TEXT,
    screenshot_path TEXT,                  -- Bij fout: pad naar debug screenshot
    FOREIGN KEY (portal_id) REFERENCES portals(id) ON DELETE CASCADE
);
```

**Migratie-strategie:**
- Bij eerste start: alle tabellen aanmaken
- Versienummer opslaan in `settings` tabel (`key='db_version'`)
- Bij update: migratie-scripts uitvoeren op basis van versienummer
- Geen Alembic in fase 1 (te complex voor lokale app), eenvoudige versie-check in `database.py`

---

## 7. API Endpoints Overzicht

Alle endpoints onder prefix `/api`.

### Auth (`/api/auth`)

| Method | Endpoint | Beschrijving |
|--------|----------|-------------|
| POST | `/api/auth/setup` | Master password instellen (eerste keer) |
| POST | `/api/auth/unlock` | Master password invoeren om app te ontgrendelen |
| POST | `/api/auth/lock` | App vergrendelen (wis key uit geheugen) |
| GET | `/api/auth/status` | Check of app ontgrendeld is + of setup nodig is |
| PUT | `/api/auth/change-password` | Master password wijzigen |

### Invoices (`/api/invoices`)

| Method | Endpoint | Beschrijving |
|--------|----------|-------------|
| GET | `/api/invoices` | Lijst van alle facturen (paginatie, filters: datum, leverancier, bron) |
| GET | `/api/invoices/{id}` | Factuurdetails ophalen |
| GET | `/api/invoices/{id}/download` | PDF bestand downloaden |
| DELETE | `/api/invoices/{id}` | Factuur verwijderen (bestand + record) |
| GET | `/api/invoices/stats` | Statistieken (totaal, per leverancier, per maand) |

### Email (`/api/email`)

| Method | Endpoint | Beschrijving |
|--------|----------|-------------|
| GET | `/api/email/configs` | Lijst van email configuraties |
| POST | `/api/email/configs` | Nieuwe email configuratie toevoegen |
| PUT | `/api/email/configs/{id}` | Email configuratie wijzigen |
| DELETE | `/api/email/configs/{id}` | Email configuratie verwijderen |
| POST | `/api/email/configs/{id}/test` | Testverbinding maken met mailserver |
| POST | `/api/email/configs/{id}/scan` | Handmatig scan starten |
| GET | `/api/email/configs/{id}/scan-status` | Status van lopende scan |

### Portals (`/api/portals`)

| Method | Endpoint | Beschrijving |
|--------|----------|-------------|
| GET | `/api/portals` | Lijst van alle portalen |
| POST | `/api/portals` | Nieuw portal toevoegen (inclusief instructies) |
| GET | `/api/portals/{id}` | Portal details + instructies |
| PUT | `/api/portals/{id}` | Portal configuratie wijzigen |
| DELETE | `/api/portals/{id}` | Portal verwijderen |
| PUT | `/api/portals/{id}/instructions` | Scrape instructies bijwerken |
| POST | `/api/portals/{id}/scrape` | Handmatig scrape starten |
| GET | `/api/portals/{id}/scrape-status` | Status van lopende scrape |
| GET | `/api/portals/{id}/logs` | Scrape history/logs bekijken |

### Settings (`/api/settings`)

| Method | Endpoint | Beschrijving |
|--------|----------|-------------|
| GET | `/api/settings` | Alle instellingen ophalen |
| PUT | `/api/settings` | Instellingen bijwerken |
| POST | `/api/settings/storage-path/browse` | Map selectie (retourneert pad-suggesties) |
| POST | `/api/settings/storage-path/validate` | Controleer of pad geldig en schrijfbaar is |

### Scheduler (`/api/scheduler`)

| Method | Endpoint | Beschrijving |
|--------|----------|-------------|
| GET | `/api/scheduler/status` | Status van alle geplande taken |
| POST | `/api/scheduler/run-all` | Alle scans en scrapes nu uitvoeren |
| PUT | `/api/scheduler/pause` | Scheduler pauzeren |
| PUT | `/api/scheduler/resume` | Scheduler hervatten |

---

## 8. Configuratie

### Eerste Setup Flow

```
1. Gebruiker start de applicatie
2. App detecteert dat er geen master password is (settings tabel leeg)
3. Frontend toont setup wizard:
   a. Stap 1: Master password instellen
   b. Stap 2: Opslagmap kiezen voor facturen
   c. Stap 3: (Optioneel) Email account toevoegen
   d. Stap 4: (Optioneel) Eerste portal toevoegen
4. Na setup: app is klaar voor gebruik
```

### Applicatie Configuratie (`config.py`)

```python
class AppConfig(BaseSettings):
    # Server
    host: str = "127.0.0.1"        # Alleen lokaal bereikbaar
    port: int = 8000
    debug: bool = False

    # Database
    db_path: str = "data/easybtw.db"

    # Playwright
    browser_headless: bool = True
    browser_timeout_ms: int = 30000

    # Scheduler
    email_scan_interval_minutes: int = 30
    portal_scrape_check_interval_minutes: int = 60

    # Opslag
    default_storage_path: str = ""  # Wordt door gebruiker ingesteld

    class Config:
        env_prefix = "EASYBTW_"    # Optioneel via environment variables
```

### Gebruikersinstellingen (in SQLite `settings` tabel)

| Key | Beschrijving | Voorbeeld |
|-----|-------------|-----------|
| `storage_path` | Map waar facturen worden opgeslagen | `~/Facturen` |
| `scan_interval` | Email scan interval in minuten | `30` |
| `language` | Interface taal | `nl` |
| `organize_by` | Submapstructuur | `none`, `year`, `supplier` |
| `db_version` | Database schema versie | `1` |
| `master_password_salt` | Base64 encoded salt | `...` |
| `master_password_verify` | Encrypted verificatie-string | `...` |

### Hoe de Gebruiker Configureert

**Email instellen:**
1. Ga naar Instellingen > Email
2. Klik "Email account toevoegen"
3. Vul in: naam, IMAP server, poort, gebruikersnaam, wachtwoord
4. Klik "Test verbinding" om te verifiëren
5. Selecteer mappen om te scannen
6. Sla op

**Portal toevoegen:**
1. Ga naar Portalen > Nieuw portal
2. Vul in: leveranciersnaam, login URL
3. Vul in: gebruikersnaam/email, wachtwoord
4. Definieer scrape-stappen via de UI:
   - Stap-voor-stap builder (dropdown: actie kiezen, selector invullen)
   - Of: JSON instructies direct plakken (advanced mode)
5. Klik "Test" om scrape te testen (niet-headless, met live preview)
6. Sla op

**Opslagmap instellen:**
1. Ga naar Instellingen > Algemeen
2. Kies opslagmap via bestandskiezer of typ pad in
3. App valideert of map bestaat en schrijfbaar is
4. Optioneel: submapstructuur kiezen (per jaar/per leverancier/geen)

---

## 9. Achtergrondtaken (Scheduler)

### APScheduler Configuratie

```python
# Periodieke taken:
# 1. Email scan: elke X minuten (instelbaar, default 30)
#    - Scant alle actieve email configs
#    - Verwerkt nieuwe emails met facturen
#
# 2. Portal scrape check: elk uur
#    - Controleert of portalen aan hun scrape_interval_days zitten
#    - Start automatisch scrape als interval verstreken
#
# Taken draaien sequentieel (geen parallelle scrapes om resource conflicts te voorkomen)
```

---

## 10. Dependencies (`requirements.txt`)

```
fastapi==0.115.*
uvicorn[standard]==0.34.*
aiosqlite==0.21.*
pydantic==2.*
pydantic-settings==2.*
python-multipart==0.0.*
cryptography==44.*
pdfplumber==0.11.*
playwright==1.49.*
apscheduler==3.10.*
```

---

## 11. Ontwikkelvolgorde

De implementatie wordt in deze volgorde gebouwd:

1. **Database + Config** - Schema, connectie, migratie
2. **Credential Store** - Fernet encryptie, master password
3. **Auth API** - Setup, unlock, lock endpoints
4. **Settings API** - Instellingen CRUD
5. **Email Scanner** - IMAP verbinding, factuurdetectie
6. **PDF Processor** - Metadata extractie, naamgeving
7. **Invoice API** - CRUD, download, statistieken
8. **Email Config API** - Email account beheer + scan triggers
9. **Portal Scraper** - Playwright engine, instructie-parser
10. **Portal API** - Portal CRUD + scrape triggers
11. **Scheduler** - Achtergrondtaken
12. **Integratie** - Alles samenvoegen, end-to-end testen

---

## 12. Beslissingen en Afwegingen

| Beslissing | Reden |
|-----------|-------|
| aiosqlite i.p.v. raw sqlite3 | Async compatibiliteit met FastAPI |
| APScheduler i.p.v. Celery | Geen externe broker nodig, past bij lokale app |
| Fernet i.p.v. AES-GCM direct | Eenvoudiger API, built-in timestamp, veilige defaults |
| PBKDF2 600k iteraties | OWASP 2024 aanbeveling voor wachtwoord-afleiding |
| JSON scrape-instructies | Eenvoudig te begrijpen, te bewerken in UI, serialiseerbaar in DB |
| Geen ORM (SQLAlchemy) | Overhead niet nodig voor eenvoudige queries, raw SQL via aiosqlite volstaat |
| Sequentieel scrapen | Voorkomt rate limiting en resource conflicts |
| Master password in-memory | Nooit op schijf opgeslagen, alleen derived key in geheugen |
