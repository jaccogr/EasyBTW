# Security Feedback - EasyBTW

**Reviewer**: [OPS_Security]
**Datum**: 2026-02-08
**Scope**: Backend (`backend/app/`), Frontend (`frontend/src/`), database, API, scraping
**Context**: Lokale applicatie, bindt alleen aan 127.0.0.1, geen publieke API

---

## 1. [MUST] Path Traversal via Invoice Download Endpoint

**Risico**: Een gebruiker (of malware op dezelfde machine) kan via het `/api/invoices/{id}/download` endpoint willekeurige bestanden van het bestandssysteem lezen. Het `stored_path` veld wordt uit de database gelezen en direct doorgegeven aan `FileResponse` zonder enige validatie dat het pad binnen de geconfigureerde `storage_path` valt.

**Locatie**: `backend/app/api/invoices.py`, regels 209-241 (`download_invoice` functie)

**Scenario**: Als een aanvaller het `stored_path` in de database kan manipuleren (bijv. via SQL injection in een ander onderdeel, of als de database-file direct bewerkt wordt), kan elk bestand op het systeem gedownload worden, inclusief `/etc/passwd`, SSH keys, of de database zelf met alle versleutelde credentials.

**Advies**: Voeg een check toe dat het `resolved` pad van `stored_path` begint met het geconfigureerde `storage_path`. Vergelijkbaar met de bestaande `resolve_unique_path` check in `backend/app/utils/filename.py` (regels 41-43). Concreet:
```python
storage_base = Path(await get_setting(db, "storage_path")).resolve()
file_path = Path(row["stored_path"]).resolve()
if not str(file_path).startswith(str(storage_base)):
    raise AppError(403, "Access denied", ...)
```

**Moeite**: Klein

---

## 2. [MUST] SSRF Bypass in Scrape Instructies via `navigate` Actie

**Risico**: De SSRF-bescherming in `PortalCreate`/`PortalUpdate` valideert alleen het `login_url` veld. Maar scrape instructies kunnen `navigate` acties bevatten met willekeurige URLs, inclusief `file://`, `http://localhost`, of interne IP-adressen. De `ScrapeStep` schema (regels 5-10 in `backend/app/schemas/portal.py`) valideert het `value` veld niet op protocol of IP-adres.

**Locatie**:
- `backend/app/schemas/portal.py`, regels 5-10 (`ScrapeStep` model — geen URL validatie op `value`)
- `backend/app/services/portal_scraper.py`, regel 181 (`page.goto(value)` zonder validatie)

**Scenario**: Een gebruiker maakt een portal aan met een geldige `login_url`, maar voegt een `navigate` instructie toe met `value: "file:///etc/passwd"` of `value: "http://169.254.169.254/latest/meta-data/"`. Playwright voert dit uit zonder restrictie. Hoewel dit een lokale app is, kan het alsnog misbruikt worden als de app per ongeluk op 0.0.0.0 gebind wordt of via een andere local proxy bereikbaar is.

**Advies**: Valideer URLs in `navigate` acties op dezelfde manier als `login_url`: alleen HTTPS toestaan, private IP-ranges blokkeren. Dit kan in de `scrape_portal` methode bij het verwerken van `navigate` stappen, of door het `ScrapeStep` schema uit te breiden met validatie wanneer `action == "navigate"`.

**Moeite**: Klein

---

## 3. [SHOULD] Fernet-sleutel Blijft in Geheugen na Inactiviteit

**Risico**: De `CredentialStore` houdt de Fernet-sleutel (`self._fernet`) onbeperkt in geheugen zolang de app draait. Er is geen automatische vergrendeling na inactiviteit. Als de gebruiker vergeet te locken en de machine onbeheerd achterlaat, blijft de app ontgrendeld en zijn alle endpoints toegankelijk.

**Locatie**: `backend/app/services/credential_store.py`, regel 20 (`self._fernet`)

**Scenario**: Gebruiker opent de app 's ochtends, ontgrendelt, en gaat naar huis zonder te locken. Iedereen met toegang tot de machine kan via `http://127.0.0.1:8001/api/email/configs` alle emailconfiguraties opvragen, scans triggeren, etc.

**Advies**: Implementeer een inactiviteits-timeout (bijv. 30 minuten) die automatisch `credential_store.lock()` aanroept. Dit kan via een middleware die `last_activity` bijhoudt, of via de scheduler. De frontend zou bij een 401-response al automatisch naar het unlock-scherm redirecten (dat werkt al via `frontend/src/lib/api.ts`, regels 8-16).

**Moeite**: Middel

---

## 4. [SHOULD] Directory Browsing Endpoint Lekt Bestandssysteemstructuur

**Risico**: Het `/api/settings/storage-path/browse` endpoint (regels 158-187 in `backend/app/api/settings.py`) stelt de volledige directorystructuur van het systeem bloot. Het accepteert elk pad als input en toont alle niet-verborgen subdirectories. Hoewel het alleen directories toont (geen bestanden), geeft dit inzicht in de structuur van het bestandssysteem.

**Locatie**: `backend/app/api/settings.py`, regels 158-187 (`browse_directories` functie)

**Scenario**: Via herhaaldelijk browsen kan een aanvaller (of kwaadaardige browser-extensie die requests doet naar localhost) de volledige directorystructuur van het systeem in kaart brengen: `/Users/`, `/Applications/`, `/etc/`, etc.

**Advies**: Beperk het browsen tot een whitelist van toplevel directories (bijv. alleen `$HOME` en subdirectories daarvan). Dit voorkomt dat het endpoint als een reconnaissance tool gebruikt kan worden. Concreet: controleer dat `target.resolve()` begint met `Path.home()` of een andere veilige root.

**Moeite**: Klein

---

## 5. [NICE] Rate Limiting Alleen In-Memory (Reset bij Herstart)

**Risico**: De brute-force bescherming op het master password (`MAX_ATTEMPTS = 3`, `COOLDOWN_SECONDS = 30` in `backend/app/services/credential_store.py`, regels 13-15) is puur in-memory. Bij het herstarten van de backend worden alle tellers gereset. Een aanvaller kan eindeloos wachtwoorden proberen door de backend steeds te herstarten, of door simpelweg 30 seconden te wachten na elke 3 pogingen.

**Locatie**: `backend/app/services/credential_store.py`, regels 13-15 en 37-48

**Scenario**: Een aanvaller met lokale toegang herstart het Python-proces en probeert opnieuw. Of automatiseert een script dat 3 pogingen doet, 30 seconden wacht, en herhaalt. Met 600k PBKDF2-iteraties is elke poging langzaam (~0.5s), dus dit is beperkt praktisch. Maar de cooldown is in theorie te omzeilen.

**Advies**: Overweeg om het aantal mislukte pogingen en de lockout-tijd in de SQLite database op te slaan in plaats van alleen in-memory. Dit overleeft herstarts. Voor een lokale app is dit een "nice to have" omdat de PBKDF2-kosten al een significante vertraging opleggen.

**Moeite**: Klein

---

## Samenvatting

| # | Prioriteit | Titel | Moeite |
|---|-----------|-------|--------|
| 1 | MUST | Path Traversal via Invoice Download | Klein |
| 2 | MUST | SSRF Bypass via Navigate Instructies | Klein |
| 3 | SHOULD | Geen Auto-Lock na Inactiviteit | Middel |
| 4 | SHOULD | Directory Browsing Lekt Systeemstructuur | Klein |
| 5 | NICE | Rate Limiting Reset bij Herstart | Klein |

## Positieve Bevindingen

De codebase bevat meerdere goede security practices:
- Fernet + PBKDF2 600k iteraties voor credential encryption is solide
- Parameterized SQL queries consistent gebruikt (geen SQL injection gevonden)
- `IMAP4_SSL` altijd gebruikt (TLS verplicht)
- Path traversal check in `resolve_unique_path` bij opslaan
- SSRF-bescherming op `login_url` met HTTPS-only en private IP blokkade
- Nieuwe Playwright browser context per sessie (geen cookie leakage)
- Database permissies (0600) en directory permissies (0700) correct gezet
- CORS beperkt tot localhost origins
- PDF magic bytes validatie bij downloads
- Frontend persists geen `isUnlocked` state naar localStorage (goed!)
