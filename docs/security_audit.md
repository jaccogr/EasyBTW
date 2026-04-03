# EasyBTW Security Audit Report

**Datum**: 2026-02-07
**Auditor**: OPS_Security
**Scope**: Architectuurontwerp en technische keuzes (pre-implementatie audit)
**Classificatie**: Intern

---

## 1. Executive Summary

EasyBTW is een lokale desktop-applicatie voor het automatisch ophalen van facturen uit e-mail en webportalen. De applicatie verwerkt gevoelige gegevens: e-mail credentials, website login-gegevens en financiele documenten. Dit rapport evalueert de voorgestelde architectuur op beveiligingsrisico's en geeft concrete aanbevelingen.

**Risicoclassificatie**: MEDIUM-HIGH - De applicatie slaat credentials op voor meerdere externe diensten (e-mail, webportalen). Een compromittering van de lokale database leidt tot blootstelling van alle opgeslagen credentials.

**Belangrijkste bevindingen**:
- Fernet encryption is acceptabel, mits de key derivation correct wordt geimplementeerd
- Master password vereist sterke key derivation (Argon2id aanbevolen)
- SQLite database moet worden versleuteld met SQLCipher
- Playwright headless browser sessies vormen een specifiek aanvalsoppervlak
- IMAP verbindingen moeten TLS afdwingen zonder uitschakelmogelijkheid

---

## 2. Credential Management

### 2.1 Fernet Encryption - Beoordeling: VOLDOENDE (met voorwaarden)

Fernet (uit de `cryptography` library) gebruikt AES-128-CBC met HMAC-SHA256 voor authenticatie. Dit is cryptografisch sterk genoeg voor lokale credential opslag.

**Vereisten voor correcte implementatie**:
- De Fernet key mag NOOIT hardcoded zijn
- De key moet worden afgeleid van het master password via een key derivation function
- Gebruik een apart salt per installatie, opgeslagen buiten de database

### 2.2 Master Password & Key Derivation - KRITIEK

**Aanbeveling: Argon2id**

| Aspect | PBKDF2 | Argon2id | Besluit |
|--------|--------|----------|---------|
| Memory-hardness | Nee | Ja | Argon2id |
| GPU-resistentie | Laag | Hoog | Argon2id |
| Standaard | NIST SP 800-132 | OWASP aanbevolen | Argon2id |
| Python library | hashlib | argon2-cffi | Beschikbaar |

**Aanbevolen Argon2id parameters**:
```
time_cost = 3        # iteraties
memory_cost = 65536   # 64 MB
parallelism = 4       # threads
hash_len = 32         # 256-bit output voor Fernet key
salt_len = 16         # 128-bit random salt
```

**Key derivation flow**:
1. Gebruiker voert master password in bij opstarten
2. Salt wordt gelezen uit een apart bestand (`data/salt.bin`)
3. Argon2id leidt een 32-byte key af
4. De eerste 32 bytes worden base64-encoded als Fernet key
5. De key wordt in-memory gehouden zolang de applicatie draait
6. Bij afsluiten wordt de key uit geheugen gewist

**Salt opslag**: Het salt moet worden opgeslagen in `data/salt.bin`, NIET in de SQLite database. Dit voorkomt dat een aanvaller met alleen de database alle benodigde informatie heeft voor een brute-force aanval.

### 2.3 In-Memory Credential Handling

**Aanbevelingen**:
- Ontsleutelde wachtwoorden mogen alleen in-memory bestaan tijdens actief gebruik
- Na gebruik van een credential (IMAP login, portal login) moet de plaintext string worden overschreven
- Python maakt dit lastig door string immutability; gebruik `bytearray` waar mogelijk en overschrijf na gebruik
- De Fernet key zelf moet bij applicatie-shutdown expliciet worden overschreven
- Overweeg `mlock()` via `ctypes` om te voorkomen dat credentials naar swap worden geschreven (optioneel, niet strikt noodzakelijk voor lokale app)

```python
# Voorbeeld patroon voor credential gebruik
credential = bytearray(decrypt_credential(encrypted_value))
try:
    use_credential(credential)
finally:
    for i in range(len(credential)):
        credential[i] = 0
```

### 2.4 Keyring Integratie - Optioneel

macOS Keychain / Windows Credential Manager kan worden overwogen voor het opslaan van het master password of de afgeleide key. Dit is een **nice-to-have** voor Fase 2, niet essentieel voor Fase 1.

**Besluit**: Fase 1 gebruikt Argon2id key derivation van master password. Keyring integratie is optioneel voor later.

---

## 3. Network Security

### 3.1 IMAP Verbindingen - KRITIEK

**Vereisten**:
- IMAP verbindingen MOETEN TLS/SSL gebruiken (`imaplib.IMAP4_SSL`)
- Poort 993 (IMAPS) is standaard; poort 143 (STARTTLS) mag als fallback
- Certificaat validatie MOET ingeschakeld zijn (standaard in Python 3.12+)
- De gebruiker mag TLS NIET uitschakelen via de UI
- Timeout instellen op IMAP verbindingen (30 seconden max)

**Configuratie**:
```python
import ssl
context = ssl.create_default_context()
# NIET doen: context.check_hostname = False
# NIET doen: context.verify_mode = ssl.CERT_NONE
imap = imaplib.IMAP4_SSL(host, port=993, ssl_context=context)
```

### 3.2 Playwright Headless Browser - HOOG RISICO

De headless browser is het meest risicovolle onderdeel. Playwright voert JavaScript uit op externe websites met opgeslagen credentials.

**Risico's**:
1. **Credential leaking**: Malafide of gecompromitteerde portalen kunnen credentials stelen via DOM-manipulatie
2. **Session hijacking**: Actieve sessies kunnen worden onderschept
3. **Malicious downloads**: Portalen kunnen malware aanbieden in plaats van PDF's
4. **JavaScript execution**: XSS-achtige aanvallen in de headless browser context

**Mitigaties**:
- Playwright browser context moet per portal-sessie worden aangemaakt en na afloop worden vernietigd (geen gedeelde cookies/storage)
- Downloads moeten worden beperkt tot PDF-bestanden (MIME type validatie)
- Gedownloade bestanden moeten in een tijdelijke directory worden geplaatst en pas na validatie naar de definitieve locatie worden verplaatst
- Stel een navigatie-timeout in (60 seconden max)
- Beperk de Playwright context: geen geolocation, geen notifications, geen camera/mic
- Log NOOIT credentials die aan Playwright worden doorgegeven

```python
# Voorbeeld: veilige browser context
context = browser.new_context(
    accept_downloads=True,
    java_script_enabled=True,  # Noodzakelijk voor portalen
    permissions=[],             # Geen extra permissions
    geolocation=None,
    locale="nl-NL",
)
context.set_default_timeout(60000)  # 60 seconden
```

### 3.3 FastAPI Localhost Binding - VEREIST

**De FastAPI server MOET exclusief op localhost (127.0.0.1) luisteren.**

```python
# main.py
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
    # NOOIT: host="0.0.0.0"
```

**Aanvullende maatregelen**:
- Geen API authenticatie nodig (localhost-only), maar overweeg een CSRF token voor state-changing operaties
- CORS moet strikt worden geconfigureerd: alleen `http://localhost:5173` (Vite dev server) en `http://localhost:3000`

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    allow_credentials=False,
)
```

### 3.4 Uitgaande Verbindingen

De applicatie maakt alleen uitgaande verbindingen naar:
1. IMAP servers (geconfigureerd door gebruiker)
2. Webportalen (geconfigureerd door gebruiker)
3. Geen telemetrie, geen update checks, geen externe API's

Dit is correct en moet zo blijven. Documenteer dit expliciet in de README.

---

## 4. Data Security

### 4.1 SQLite Database Encryption - AANBEVOLEN

**Aanbeveling: Gebruik SQLCipher voor encryption at rest.**

De SQLite database bevat versleutelde credentials, maar ook metadata die gevoelig kan zijn (welke portalen zijn geconfigureerd, e-mailadressen, factuurnamen). SQLCipher versleutelt de gehele database.

**Alternatief** (als SQLCipher te complex is voor Fase 1): Zorg dat de database in een directory staat met restrictieve permissions (0700) en documenteer dat de gebruiker verantwoordelijk is voor disk encryption (FileVault op macOS, BitLocker op Windows).

**Besluit**: SQLCipher is aanbevolen maar niet verplicht voor Fase 1. Minimaal moeten file permissions worden ingesteld en disk encryption worden aanbevolen.

### 4.2 Logging - KRITIEK

**Regels voor logging**:
- NOOIT loggen: wachtwoorden, tokens, API keys, e-mail content, Fernet keys
- WEL loggen: acties (scan gestart, factuur gevonden, portal bezocht), fouten (connectie mislukt, parse error)
- Log level: INFO voor normale operatie, DEBUG alleen voor development
- Credentials in error messages moeten worden gemaskeerd: `user@exam***` in plaats van het volledige adres

```python
# FOUT
logger.info(f"Connecting to IMAP with password {password}")

# GOED
logger.info(f"Connecting to IMAP server {host} as {mask_email(email)}")
```

### 4.3 Bestandsnaamgeving & Path Traversal - KRITIEK

De bestandsnaam `YYYYMMDD Leverancier.pdf` wordt deels afgeleid van externe input (leveranciernaam uit e-mail of portal). Dit is een path traversal risico.

**Vereisten**:
- Leveranciernaam moet worden gesanitized: alleen alfanumerieke tekens, spaties, punten en hyphens toestaan
- Verwijder directory separators (`/`, `\`, `..`)
- Beperk bestandsnaamlengte tot 200 tekens
- Valideer dat het uiteindelijke pad binnen de geconfigureerde opslagmap valt (gebruik `os.path.realpath()` en controleer prefix)

```python
import os
import re

def sanitize_filename(supplier_name: str, date: str) -> str:
    # Alleen veilige tekens toestaan
    safe_name = re.sub(r'[^\w\s.\-]', '', supplier_name).strip()
    safe_name = safe_name[:100]  # Max lengte leveranciernaam
    if not safe_name:
        safe_name = "Onbekend"
    return f"{date} {safe_name}.pdf"

def safe_save_path(base_dir: str, filename: str) -> str:
    full_path = os.path.realpath(os.path.join(base_dir, filename))
    if not full_path.startswith(os.path.realpath(base_dir)):
        raise ValueError("Path traversal detected")
    return full_path
```

### 4.4 Tijdelijke Bestanden

- Downloads van Playwright moeten in een system temp directory worden geplaatst
- Na verwerking (validatie, hernoemen, verplaatsen) moeten temp bestanden worden verwijderd
- Gebruik `tempfile.TemporaryDirectory()` als context manager voor automatische cleanup

---

## 5. Input Validatie

### 5.1 SQL Injection Preventie - VERPLICHT

**Alle database queries MOETEN parameterized queries gebruiken.**

```python
# FOUT
cursor.execute(f"SELECT * FROM portals WHERE name = '{name}'")

# GOED
cursor.execute("SELECT * FROM portals WHERE name = ?", (name,))
```

Als SQLAlchemy of een ORM wordt gebruikt, zijn parameterized queries standaard. Gebruik NOOIT string formatting voor SQL queries.

### 5.2 Path Traversal - Zie Sectie 4.3

Alle paden die van gebruikersinput worden afgeleid moeten worden gevalideerd:
- Opslagmap configuratie
- Leveranciernamen in bestandsnamen
- Portal scraper script paden

### 5.3 XSS Preventie in Frontend

React escaped standaard alle output in JSX, wat de meeste XSS-vectoren voorkomt.

**Let op**:
- Gebruik NOOIT `dangerouslySetInnerHTML` met niet-gesanitizede data
- Factuurnamen en leveranciernamen uit externe bronnen moeten als tekst worden gerenderd, niet als HTML
- URL's van portalen moeten worden gevalideerd op protocol (alleen `https://`)

### 5.4 SSRF Risico's bij Portal URL Configuratie

De gebruiker kan portal URL's configureren die Playwright bezoekt. Dit is inherent een SSRF-risico.

**Mitigaties**:
- Valideer dat portal URL's `https://` gebruiken (geen `file://`, `javascript:`, `data:`, `ftp://`)
- Blokkeer private IP-bereiken in portal URL's: `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`
- Blokkeer `localhost` en `0.0.0.0` als portal host
- Log elke portal URL die wordt bezocht

```python
from urllib.parse import urlparse
import ipaddress

BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
]

def validate_portal_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False
    if parsed.hostname in ("localhost", "0.0.0.0"):
        return False
    try:
        ip = ipaddress.ip_address(parsed.hostname)
        for network in BLOCKED_NETWORKS:
            if ip in network:
                return False
    except ValueError:
        pass  # Hostname is not an IP, which is fine
    return True
```

---

## 6. Privacy & Compliance (AVG/GDPR)

### 6.1 Data Lokaliteit - STERK PUNT

Alle data wordt lokaal opgeslagen. Er is geen externe server, geen cloud storage, geen telemetrie. Dit is een groot voordeel voor AVG compliance.

**Documenteer expliciet**:
- Welke data wordt opgeslagen (e-mailadressen, portalnamen, credentials, factuur-metadata)
- Waar de data wordt opgeslagen (locatie op schijf)
- Dat er geen data naar externe partijen wordt verstuurd

### 6.2 Data Minimalisatie

**Aanbevelingen**:
- Sla geen volledige e-mail bodies op, alleen metadata (onderwerp, afzender, datum) die nodig is voor factuurdetectie
- Sla geen e-mail wachtwoorden in plaintext op in logs of debug output
- Verwijder tijdelijke bestanden na verwerking
- Bewaar geen browsersessies of cookies na portal scraping

### 6.3 Recht op Verwijdering

De applicatie MOET een "Wis alle data" functie hebben die:
1. De SQLite database verwijdert
2. Het salt bestand verwijdert
3. Alle geconfigureerde opslagmappen NIET verwijdert (die bevatten de daadwerkelijke facturen die de gebruiker wil behouden)
4. Een bevestigingsdialoog toont voordat data wordt gewist

Overweeg ook een export-functie zodat de gebruiker een overzicht kan krijgen van alle opgeslagen data (AVG inzagerecht).

---

## 7. Dependency Security

### 7.1 Backend Dependencies

| Package | Doel | Risico | Aanbeveling |
|---------|------|--------|-------------|
| fastapi | Web framework | Laag | Gebruik latest stable |
| uvicorn | ASGI server | Laag | Standaard keuze |
| cryptography | Fernet encryption | Laag | Veelgebruikt, goed onderhouden |
| argon2-cffi | Key derivation | Laag | OWASP aanbevolen |
| playwright | Web scraping | Medium | Grote dependency, houd up-to-date |
| pdfplumber | PDF parsing | Medium | PDF parsing kan kwetsbaar zijn, update regelmatig |
| imaplib | E-mail | Laag | Standaard library |

### 7.2 Frontend Dependencies

| Package | Doel | Risico | Aanbeveling |
|---------|------|--------|-------------|
| react | UI framework | Laag | Standaard keuze |
| vite | Build tool | Laag | Standaard keuze |
| tailwindcss | Styling | Laag | Geen runtime risico |
| shadcn/ui | Componenten | Laag | Lokaal gekopieerd, niet runtime |

### 7.3 Dependency Management

**Vereisten**:
- Gebruik `requirements.txt` met pinned versies (exact, niet `>=`)
- Gebruik `package-lock.json` voor frontend
- Voer periodiek `pip audit` en `npm audit` uit
- Minimaliseer het aantal dependencies: gebruik standaard libraries waar mogelijk
- Overweeg `pip-audit` als dev dependency voor geautomatiseerde kwetsbaarheidsscans

---

## 8. Operationele Beveiliging

### 8.1 Applicatie Start/Stop

**Aanbevelingen**:
- De applicatie moet starten met een master password prompt
- Na 3 foute pogingen: wacht 30 seconden voor de volgende poging (rate limiting)
- Bij afsluiten: wis de Fernet key uit geheugen, sluit alle IMAP verbindingen, vernietig Playwright browser contexts
- Overweeg een auto-lock na inactiviteit (bijv. 30 minuten)

### 8.2 File Permissions

Bij eerste start moet de applicatie:
- De `data/` directory aanmaken met permissions `0700` (alleen eigenaar)
- De SQLite database aanmaken met permissions `0600`
- Het salt bestand aanmaken met permissions `0600`

```python
import os
import stat

def ensure_secure_directory(path: str):
    os.makedirs(path, mode=0o700, exist_ok=True)

def ensure_secure_file(path: str):
    if os.path.exists(path):
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)  # 0600
```

### 8.3 Updates

De applicatie draait volledig lokaal. Er is geen auto-update mechanisme nodig in Fase 1. Documenteer hoe de gebruiker handmatig kan updaten.

### 8.4 Backup

De gebruiker moet worden geinformeerd dat zij verantwoordelijk zijn voor backups van:
- De `data/` directory (database en salt)
- De geconfigureerde opslagmap met facturen

De applicatie kan een export-functie bieden die de configuratie (zonder plaintext credentials) exporteert.

---

## 9. Samenvatting Beslissingen

| Onderwerp | Besluit | Prioriteit |
|-----------|---------|------------|
| Key derivation | PBKDF2 600k iteraties (eigenaar besluit) | VERPLICHT |
| Encryption | Fernet met afgeleide key | VERPLICHT |
| Salt opslag | In SQLite settings tabel (eigenaar besluit) | VERPLICHT |
| IMAP | Alleen TLS/SSL, certificaat validatie aan, GEEN toggle in UI (eigenaar besluit) | VERPLICHT |
| FastAPI binding | Alleen 127.0.0.1 | VERPLICHT |
| CORS | Alleen localhost origins | VERPLICHT |
| SQL queries | Parameterized queries | VERPLICHT |
| Path traversal | Sanitize bestandsnamen, valideer paden | VERPLICHT |
| Logging | Geen credentials in logs | VERPLICHT |
| Portal URL validatie | HTTPS only, blokkeer private IPs | VERPLICHT |
| Playwright isolatie | Nieuwe context per sessie, vernietig na gebruik | VERPLICHT |
| File permissions | 0700 voor data dir, 0600 voor bestanden | VERPLICHT |
| Download validatie | MIME type check, temp dir, dan verplaats | VERPLICHT |
| SQLCipher | Encryption at rest | AANBEVOLEN |
| Keyring integratie | OS keychain voor master key | OPTIONEEL (Fase 2) |
| Auto-lock | Timeout na inactiviteit | OPTIONEEL (Fase 2) |
| SSRF bescherming | Blokkeer private IPs in portal URLs | VERPLICHT |
| Data wis functie | Gebruiker kan alle data verwijderen | VERPLICHT |

---

## 10. Checklist voor Development Team

Onderstaande checklist moet worden afgevinkt voordat de applicatie als "klaar" wordt beschouwd:

- [ ] Master password key derivation via PBKDF2 met 600.000 iteraties
- [ ] Fernet key wordt afgeleid van master password, niet hardcoded
- [ ] Salt opgeslagen in SQLite settings tabel
- [ ] IMAP gebruikt uitsluitend TLS/SSL
- [ ] FastAPI luistert alleen op 127.0.0.1
- [ ] CORS beperkt tot localhost
- [ ] Alle SQL queries zijn parameterized
- [ ] Bestandsnamen worden gesanitized
- [ ] Paden worden gevalideerd tegen path traversal
- [ ] Geen credentials in log output
- [ ] Playwright context wordt vernietigd na elke sessie
- [ ] Downloads worden gevalideerd op bestandstype
- [ ] Temp bestanden worden opgeruimd
- [ ] File permissions zijn restrictief ingesteld
- [ ] Portal URL's worden gevalideerd (HTTPS, geen private IPs)
- [ ] Data wis functie is geimplementeerd
- [ ] Dependencies zijn gepinned met exacte versies
- [ ] `pip audit` en `npm audit` geven geen kritieke kwetsbaarheden

---

## 11. Bevindingen uit Architectuurplannen

Na review van `docs/backend_plan.md` en `docs/frontend_plan.md` zijn de volgende aanvullende bevindingen geidentificeerd:

### 11.1 Backend Plan - Bevindingen

**B1: Salt opslag in database (RISICO - MEDIUM)**
Het backend plan slaat `master_password_salt` op in de SQLite `settings` tabel. Dit betekent dat een aanvaller die de database in handen krijgt, zowel de salt als de versleutelde credentials heeft. Aanbeveling: sla salt op in een apart bestand (`data/salt.bin`), niet in de database. Dit voegt een extra laag toe: de aanvaller moet twee bestanden bemachtigen.

**B2: PBKDF2 vs Argon2id (DISCUSSIEPUNT)**
Het backend plan kiest PBKDF2 met 600.000 iteraties. Dit is OWASP-conform en acceptabel, maar Argon2id biedt betere bescherming tegen GPU-aanvallen door memory-hardness. Aanbeveling: gebruik Argon2id als primaire keuze. PBKDF2 met 600k iteraties is een acceptabel alternatief als het team besluit de extra dependency (argon2-cffi) te vermijden.

**B3: Verificatie-string patroon (GOEDGEKEURD)**
Het gebruik van een encrypted verificatie-string ("EASYBTW_VERIFY") om verkeerde master passwords te detecteren is een goed patroon. Dit voorkomt stille decryptie-fouten.

**B4: Debug screenshots in `data/debug/` (RISICO - LAAG)**
Bij scrape-fouten worden screenshots opgeslagen. Deze screenshots kunnen gevoelige informatie bevatten (login pagina's, portal content). Aanbeveling: screenshots automatisch verwijderen na 7 dagen, en nooit credentials zichtbaar in screenshots (wachtwoordvelden moeten gemaskeerd zijn in de browser).

**B5: Scrape instructies met template variabelen (RISICO - MEDIUM)**
Het `{{password}}` template systeem vervangt placeholders met ontsleutelde credentials. Zorg ervoor dat:
- Template variabelen alleen worden vervangen in `fill` acties (niet in `navigate` URL's waar ze in server logs terecht kunnen komen)
- De vervangen waarden nooit worden gelogd
- Na gebruik de in-memory strings worden gewist waar mogelijk

**B6: Geen rate limiting op auth endpoints (RISICO - MEDIUM)**
Het backend plan heeft geen rate limiting op `/api/auth/unlock`. Een aanvaller met lokale toegang kan brute-force aanvallen uitvoeren op het master password. Aanbeveling: implementeer exponential backoff (1s, 2s, 4s, 8s, max 30s) na mislukte pogingen.

**B7: SSE endpoint voor scan status (RISICO - LAAG)**
Server-Sent Events zijn eenrichtingsverkeer en vormen geen groot risico. Zorg er wel voor dat geen credentials worden verstuurd via SSE events.

### 11.2 Frontend Plan - Bevindingen

**F1: Auth token in sessionStorage (RISICO - LAAG)**
Het frontend plan slaat een auth_token op in `sessionStorage`. Voor een localhost-only applicatie is dit acceptabel. Het token verdwijnt automatisch bij het sluiten van de browser tab. Zorg ervoor dat het token geen credentials bevat, maar slechts een sessie-identifier.

**F2: SSL/TLS toggle in Email Config UI (RISICO - HOOG)**
Het frontend plan vermeldt een "SSL/TLS toggle (standaard aan)" in de email configuratie. Dit MAG NIET uitschakelbaar zijn. Verwijder deze toggle uit de UI. TLS/SSL moet altijd verplicht zijn. Gebruikers kunnen onbewust TLS uitschakelen en hun credentials onversleuteld versturen.

**F3: Portal URL validatie in frontend (AANVULLING)**
De frontend portal wizard accepteert een URL. Valideer deze met het `url()` zod-schema, maar voeg ook backend-validatie toe voor HTTPS-only en private IP blokkering. Frontend validatie is onvoldoende als enige maatregel.

**F4: PDF preview in-app (RISICO - LAAG)**
Het plan vermeldt een PDF preview modal. Als een iframe of embedded PDF viewer wordt gebruikt, zorg er dan voor dat alleen lokale bestanden worden geladen (geen externe URL's). Gebruik `sandbox` attribuut op iframes.

**F5: Import/Export configuratie (RISICO - MEDIUM)**
De settings pagina biedt een "Import configuratie" optie. Een kwaadaardige import file kan:
- Path traversal bevatten in opslagpaden
- Malformed data bevatten die SQL injection triggert
- Onveilige portal URL's bevatten
Alle geimporteerde data MOET dezelfde validatie doorlopen als handmatig ingevoerde data.

**F6: Master password minimumlengte (AANVULLING)**
Het frontend zod-schema vereist minimaal 8 tekens. Overweeg een sterkte-indicator (geen blokkering, maar wel visuele feedback) en het blokkeren van veelgebruikte wachtwoorden (top 1000 lijst).

### 11.3 Cross-cutting Bevindingen

**C1: Geen CSRF bescherming (RISICO - LAAG)**
Hoewel de API localhost-only is, kan een malafide website via JavaScript requests sturen naar `localhost:8000` (DNS rebinding aanval). De CORS configuratie blokkeert dit grotendeels, maar overweeg een custom header check (bijv. `X-Requested-With: EasyBTW`) als extra maatregel.

**C2: Error messages naar frontend (RISICO - LAAG)**
De backend stuurt gedetailleerde foutmeldingen naar de frontend. Zorg ervoor dat stack traces en interne paden niet naar de frontend worden gestuurd in productie-modus.

**C3: Database migratie zonder Alembic (RISICO - LAAG)**
Het versienummer-systeem voor migraties is eenvoudig en voldoende voor fase 1. Zorg er wel voor dat migratie-scripts geen SQL injection bevatten (gebruik ook hier parameterized queries waar data wordt verplaatst).
