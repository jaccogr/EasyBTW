# EasyBTW - Automatische Factuur Manager

## Project Overzicht
Lokale app die automatisch facturen ophaalt uit e-mail en webportalen, opslaat met gestandaardiseerde naamgeving (`YYYYMMDD Leverancier.pdf`).

## Tech Stack
- **Backend**: Python 3.12+ / FastAPI / SQLite / aiosqlite
- **Frontend**: React 18+ / Vite / Tailwind CSS / shadcn/ui / Zustand / TanStack Query v5
- **Scraping**: Playwright (headless)
- **Security**: Fernet encryption, PBKDF2 600k iteraties, TLS verplicht

## Projectstructuur
```
EasyBTW/
├── backend/
│   ├── app/
│   │   ├── main.py, config.py, database.py, dependencies.py, exceptions.py
│   │   ├── api/          (auth, email_config, invoices, portals, scheduler, settings)
│   │   ├── models/       (database modellen)
│   │   ├── schemas/      (pydantic schemas)
│   │   ├── services/     (credential_store, email_scanner, pdf_processor, portal_scraper, scheduler)
│   │   └── utils/
│   ├── tests/            (unit, integration, edge_cases, security, performance, fixtures)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/        (unlock, onboarding, dashboard, email-config, portal-management, portal-wizard, invoice-browser, settings)
│   │   ├── components/   (email, invoices, layout, portals, shared, ui, wizard)
│   │   ├── hooks/        (API hooks)
│   │   ├── stores/       (Zustand stores)
│   │   └── types/
│   └── vite.config.ts
├── docs/                 (plannen, reviews, security audit)
└── data/                 (SQLite + config)
```

---

## Huidige Status

### ✅ Wat werkt
- Backend start, 232/233 tests slagen
- Frontend bouwt, routing + auth guard + layout staan
- Unlock/setup flow, dashboard, alle pagina's aanwezig
- Portal scraper met Playwright, email scanner met IMAP
- Credential encryption met Fernet/PBKDF2

### ❌ Wat nog niet getest/geverifieerd is
- End-to-end flow: unlock → email scannen → facturen verschijnen in UI
- Portal scraping van echte sites (Anthropic, telecom, etc.)
- Of de UI daadwerkelijk data toont van de backend
- Mobile responsiveness
- Error states in de UI

### 🐛 Bekende issues
- 1 falende test: `test_auth_failure_raises_immediately` (regex mismatch op error message)
- Frontend bundle > 500KB (code-splitting nodig)

---

## Fasering & Agent Teams

### Principe
**Eerst werkende software, dan reviews.** Geen parallelle planning-teams meer. Elke fase levert iets op dat je kunt zien en testen.

### Fase 1: End-to-end smoke test (Backend_Dev + Frontend_Dev)
**Doel**: Bewijs dat de happy path werkt — unlock → facturen ophalen → facturen zien.

**Backend_Dev:**
- Fix de falende test
- Verifieer dat email scan endpoint daadwerkelijk PDFs ophaalt en opslaat
- Verifieer dat portal scan endpoint werkt met minimaal 1 echte portal

**Frontend_Dev:**
- Start backend + frontend samen, loop door de hele flow
- Fix eventuele API connectie-problemen
- Verifieer dat facturen in de invoice browser verschijnen na scan

**Klaar-criterium**: Je kunt de app starten, unlocken, een email scan triggeren, en de gevonden facturen zien in de UI.

### Fase 2: Runtime verificatie (Tester)
**Doel**: Geautomatiseerd bewijs dat het werkt.

**Tester:**
- Draai `verify_runtime.py` (visual-testing skill) op de draaiende app
- Schrijf E2E test voor de happy path met Playwright
- Controleer console errors, screenshot desktop + mobile
- Lever VERIFICATION.md op

**Klaar-criterium**: VERIFICATION.md toont ✅ op startup, console, screenshots, interacties.

### Fase 3: Review op werkende software (UX_Researcher + OPS_Security)
**Doel**: Review op basis van echte, werkende app — niet op plannen.

**UX_Researcher:**
- Bekijk screenshots uit fase 2
- Loop zelf door de app (of bekijk recording)
- Lever max 5 concrete verbeterpunten (geen frameworks, geen persona's — gewoon: "dit is verwarrend, doe X")

**OPS_Security:**
- Review actuele code, niet plannen
- Lever max 5 security adviezen met prioriteit (MUST/SHOULD/NICE)
- Eigenaar beslist welke worden opgepakt

### Fase 4: Iteratie (Backend_Dev + Frontend_Dev)
Verwerk feedback uit fase 3. Herhaal fase 2-4 tot tevreden.

---

## Agent Team Regels

### Rolverdeling

| Agent | Mag wijzigen | Mag NIET |
|-------|-------------|----------|
| **Backend_Dev** | `backend/`, tests | frontend code |
| **Frontend_Dev** | `frontend/` | backend code |
| **Tester** | `tests/`, `e2e/`, VERIFICATION.md | applicatie code |
| **UX_Researcher** | `docs/ux_*.md` | code |
| **OPS_Security** | `docs/security_*.md` | code (alleen advies) |

### Communicatie
- Beslissingen loggen als `[Agent_Naam]` in Team Besluiten Log hieronder
- Eigenaar besluiten als `[EIGENAAR]`
- OPS_Security altijd als `[OPS_Security] ADVIES:` — eigenaar beslist

### Spawn regels
- **Fase 1**: Spawn alleen Backend_Dev + Frontend_Dev
- **Fase 2**: Spawn alleen Tester
- **Fase 3**: Spawn UX_Researcher + OPS_Security
- **Nooit alle 5 tegelijk** — coördinatie-overhead is groter dan de winst

### Spawn Prompts

**Backend_Dev:**
> Jij bent de backend developer voor EasyBTW. Lees CLAUDE.md. We zitten in Fase 1: de happy path moet end-to-end werken. Fix de falende test, verifieer dat email scan en portal scan daadwerkelijk PDFs ophalen. Werk alleen in backend/. Log beslissingen als [Backend_Dev].

**Frontend_Dev:**
> Jij bent de frontend developer voor EasyBTW. Lees CLAUDE.md. We zitten in Fase 1: de happy path moet end-to-end werken. Start backend + frontend, loop door unlock → scan → facturen bekijken. Fix wat niet werkt. Werk alleen in frontend/. Log beslissingen als [Frontend_Dev].

**Tester:**
> Jij bent de QA tester voor EasyBTW. Lees CLAUDE.md. We zitten in Fase 2. Gebruik de visual-testing skill (~/.claude/skills/visual-testing/) om verify_runtime.py te draaien op de app. Schrijf ook een E2E Playwright test voor de happy path. Lever VERIFICATION.md op. Log als [Tester].

**UX_Researcher:**
> Jij bent de UX reviewer voor EasyBTW. Lees CLAUDE.md. We zitten in Fase 3. Bekijk de screenshots in VERIFICATION.md en loop door de app. Lever max 5 concrete, actionable verbeterpunten op in docs/ux_feedback.md. Geen frameworks of persona's — gewoon wat beter moet en hoe. Log als [UX_Researcher].

**OPS_Security:**
> Jij bent de security reviewer voor EasyBTW. Lees CLAUDE.md. We zitten in Fase 3. Review de actuele code in backend/ en frontend/. Lever max 5 security adviezen in docs/security_feedback.md met prioriteit MUST/SHOULD/NICE. Je wijzigt GEEN code. Log als [OPS_Security] ADVIES:.

---

## Security Besluiten
- Fernet encryption + PBKDF2 600k iteraties voor credentials
- TLS/SSL verplicht voor IMAP, geen toggle in UI
- Server bindt alleen aan 127.0.0.1
- Parameterized SQL queries
- Sanitized bestandsnamen + path traversal check
- Playwright: nieuwe browser context per sessie

## Team Besluiten Log

### Architectuur
- [EIGENAAR] Python/FastAPI + React/Vite
- [EIGENAAR] SQLite lokaal, geen cloud
- [EIGENAAR] Playwright voor scraping
- [EIGENAAR] Fernet/PBKDF2 voor encryption

### Eigenaar Besluiten
- [EIGENAAR] PBKDF2 600k iteraties: GOEDGEKEURD
- [EIGENAAR] Salt in SQLite: GOEDGEKEURD
- [EIGENAAR] SSL toggle UI: VERWIJDERD (TLS altijd verplicht)
- [EIGENAAR] Backend + frontend plan: GOEDGEKEURD
- [EIGENAAR] UX BLOCKERs (portal templates, email presets): VERWERKEN bij implementatie
