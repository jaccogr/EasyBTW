# EasyBTW Frontend Architectuurplan

## 1. Projectstructuur

```
frontend/
├── index.html
├── package.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts
├── tailwind.config.ts
├── postcss.config.js
├── components.json                  # shadcn/ui configuratie
├── public/
│   └── favicon.svg
└── src/
    ├── main.tsx                     # Entry point, React root
    ├── App.tsx                      # Router setup, ThemeProvider, layout
    ├── index.css                    # Tailwind directives + CSS variabelen
    ├── lib/
    │   ├── utils.ts                 # cn() helper (shadcn), formatDate, etc.
    │   └── api.ts                   # Axios instance, base URL, interceptors
    ├── hooks/
    │   ├── use-invoices.ts          # React Query hooks voor facturen
    │   ├── use-portals.ts           # React Query hooks voor portalen
    │   ├── use-email-config.ts      # React Query hooks voor e-mail config
    │   ├── use-settings.ts          # React Query hooks voor instellingen
    │   └── use-theme.ts             # Dark/light mode hook
    ├── stores/
    │   └── app-store.ts             # Zustand store (globale UI state)
    ├── types/
    │   └── index.ts                 # TypeScript interfaces en types
    ├── components/
    │   ├── ui/                      # shadcn/ui basis componenten (Button, Input, etc.)
    │   ├── layout/
    │   │   ├── app-layout.tsx       # Hoofdlayout met sidebar + content area
    │   │   ├── sidebar.tsx          # Navigatie sidebar
    │   │   ├── header.tsx           # Top bar met breadcrumbs, theme toggle
    │   │   └── mobile-nav.tsx       # Mobile hamburger menu
    │   ├── invoices/
    │   │   ├── invoice-table.tsx    # Tabel met facturen (sorteerbaar, filterbaar)
    │   │   ├── invoice-row.tsx      # Enkele factuur rij
    │   │   ├── invoice-filters.tsx  # Filter panel (datum, leverancier, bron)
    │   │   └── invoice-preview.tsx  # PDF preview modal
    │   ├── portals/
    │   │   ├── portal-list.tsx      # Lijst van geconfigureerde portalen
    │   │   ├── portal-card.tsx      # Kaart per portal met status
    │   │   └── portal-form.tsx      # Formulier voor portal CRUD
    │   ├── wizard/
    │   │   ├── wizard-container.tsx # Multi-step wizard container
    │   │   ├── step-url.tsx         # Stap 1: URL invoeren
    │   │   ├── step-credentials.tsx # Stap 2: Login-gegevens
    │   │   ├── step-navigation.tsx  # Stap 3: Navigatie naar factuurpagina
    │   │   ├── step-download.tsx    # Stap 4: Download instructies
    │   │   └── step-confirm.tsx     # Stap 5: Bevestiging en test
    │   ├── email/
    │   │   ├── email-config-form.tsx# IMAP configuratie formulier
    │   │   ├── mailbox-selector.tsx # Mailbox/folder selectie
    │   │   └── scan-status.tsx      # Status van laatste scan
    │   └── shared/
    │       ├── status-badge.tsx     # Status indicator (success, error, pending)
    │       ├── confirm-dialog.tsx   # Bevestigingsdialoog
    │       ├── empty-state.tsx      # Lege staat placeholder
    │       ├── loading-skeleton.tsx # Skeleton loaders
    │       ├── password-input.tsx   # Wachtwoord veld met show/hide toggle
    │       └── page-header.tsx      # Pagina titel + beschrijving + acties
    └── pages/
        ├── dashboard.tsx            # Dashboard overzicht
        ├── email-config.tsx         # E-mail configuratie pagina
        ├── portal-management.tsx    # Portal overzicht pagina
        ├── portal-wizard.tsx        # Portal wizard pagina
        ├── invoice-browser.tsx      # Factuur browser pagina
        ├── settings.tsx             # Instellingen pagina
        └── unlock.tsx               # Master password unlock scherm
```

## 2. Pagina's -- Gedetailleerd Ontwerp

### 2.1 Unlock (Master Password)

**Route**: `/unlock`
**Doel**: Eerste scherm bij opstarten. Gebruiker voert master password in om de applicatie te ontgrendelen.

**Elementen**:
- EasyBTW logo + naam
- Master password invoerveld (met show/hide toggle)
- "Ontgrendel" knop
- Bij eerste gebruik: optie om master password aan te maken (met bevestigingsveld)
- Foutmelding bij verkeerd wachtwoord

**Gedrag**:
- Na succesvolle ontgrendeling: redirect naar Dashboard
- Wachtwoord wordt naar backend gestuurd die de encryption key valideert
- Geen "wachtwoord vergeten" flow (lokale app, data is versleuteld)

---

### 2.2 Dashboard

**Route**: `/` (na unlock)
**Doel**: Overzicht van de huidige status en snelle acties.

**Elementen**:
- **Statistieken kaarten** (bovenaan):
  - Totaal facturen deze maand
  - Facturen vandaag opgehaald
  - Actieve portalen
  - Volgende geplande scan (tijd)
- **Recente facturen** (tabel, laatste 10):
  - Datum | Leverancier | Bron (email/portal) | Status
  - Klikbaar om PDF te openen
- **Snelle acties**:
  - "Scan nu" knop (handmatig email scan triggeren)
  - "Portal toevoegen" knop
  - "Facturen bekijken" link
- **Scan status panel**:
  - Laatste scan tijdstip
  - Resultaat (aantal gevonden, fouten)
  - Actieve scan indicator (spinner als scan bezig is)

---

### 2.3 Email Configuratie

**Route**: `/email`
**Doel**: IMAP instellingen configureren en beheren.

**Elementen**:
- **IMAP instellingen formulier**:
  - Server adres (tekstveld, bijv. `imap.gmail.com`)
  - Poort (nummer, standaard 993)
  - Gebruikersnaam / e-mailadres
  - Wachtwoord (of app-specifiek wachtwoord)
  - SSL/TLS toggle (standaard aan)
  - "Verbinding testen" knop
- **Mailbox selectie**:
  - Na succesvolle verbinding: dropdown/checkbox lijst van beschikbare mappen
  - Selecteer welke mappen gescand worden (bijv. INBOX, Facturen)
- **Scan instellingen**:
  - Scan frequentie (dropdown: elke 15 min, 30 min, 1 uur, 4 uur, dagelijks)
  - Zoektermen aanpassen (standaard: "factuur", "invoice", "rekening", "bill")
  - Datum bereik (scan vanaf datum)
- **Scan historie**:
  - Lijst van laatste 20 scans met tijdstip, resultaat, eventuele fouten

**Validatie**:
- Server: verplicht, geldig hostname/IP
- Poort: verplicht, nummer 1-65535
- Gebruikersnaam: verplicht
- Wachtwoord: verplicht

---

### 2.4 Portal Management

**Route**: `/portals`
**Doel**: Overzicht en beheer van geconfigureerde webportalen.

**Elementen**:
- **Portal lijst** (kaarten of tabel):
  - Portalnaam (bijv. "Anthropic", "KPN", "OpenAI")
  - URL
  - Laatste scan tijdstip
  - Status badge (actief/inactief/fout)
  - Acties: Bewerken, Verwijderen, Nu scannen
- **Toevoegen knop**: Navigeert naar Portal Wizard
- **Zoekbalk**: Filter portalen op naam
- **Lege staat**: Illustratie + tekst als er nog geen portalen zijn geconfigureerd

---

### 2.5 Portal Wizard

**Route**: `/portals/new` en `/portals/:id/edit`
**Doel**: Stapsgewijze configuratie van een nieuw webportal.

**Stappen**:

1. **URL & Naam** (step-url):
   - Portal naam (tekstveld)
   - Website URL (tekstveld)
   - Optioneel: notities

2. **Login-gegevens** (step-credentials):
   - Gebruikersnaam/e-mailadres
   - Wachtwoord
   - Optioneel: 2FA methode (dropdown: geen, TOTP, SMS)
   - Credentials worden versleuteld opgeslagen

3. **Navigatie-instructies** (step-navigation):
   - Beschrijving: "Beschrijf de stappen om bij de factuurpagina te komen"
   - Stappen toevoegen (volgorde):
     - Type: Klik op element / Navigeer naar URL / Wacht op element
     - CSS selector of tekst om te matchen
     - Optioneel: screenshot referentie
   - Visuele preview (indien mogelijk)

4. **Download-instructies** (step-download):
   - Hoe facturen te herkennen (CSS selector voor download links/knoppen)
   - Datumformaat op de portal (dropdown: DD-MM-YYYY, YYYY-MM-DD, etc.)
   - Leveranciersnaam voor bestandsnaamgeving

5. **Bevestiging & Test** (step-confirm):
   - Samenvatting van alle configuratie
   - "Test configuratie" knop (probeert in te loggen en facturen te vinden)
   - Testresultaat weergave
   - "Opslaan" knop

**Wizard UX**:
- Stappenbalk bovenaan (1 -- 2 -- 3 -- 4 -- 5)
- Vorige/Volgende knoppen onderaan
- Progressie wordt lokaal bewaard (niet verloren bij navigatie)
- Elke stap valideert voordat je verder kunt

---

### 2.6 Invoice Browser

**Route**: `/invoices`
**Doel**: Alle opgehaalde facturen browsen, filteren en openen.

**Elementen**:
- **Filter panel** (boven de tabel of als sidebar):
  - Datumbereik (van - tot, met datepicker)
  - Leverancier (dropdown/autocomplete, gevuld vanuit bestaande data)
  - Bron (dropdown: Alle, Email, Portal)
  - Zoeken op bestandsnaam
- **Factuur tabel** (sorteerbaar):
  - Kolommen: Datum | Leverancier | Bestandsnaam | Bron | Grootte | Acties
  - Sortering: klik op kolomheader
  - Paginering (25, 50, 100 per pagina)
- **Acties per factuur**:
  - PDF openen (nieuw tabblad of in-app preview)
  - Bestand locatie openen (map in Finder/Explorer)
  - Verwijderen (met bevestiging)
- **Bulk acties**:
  - Selecteer meerdere facturen
  - Bulk verwijderen
- **Lege staat**: Tekst + link naar email config of portal wizard

---

### 2.7 Settings

**Route**: `/settings`
**Doel**: Algemene applicatie-instellingen.

**Secties**:
- **Opslag**:
  - Opslagmap voor facturen (pad selectie via native folder picker of tekstveld)
  - Huidige mapgrootte weergave
- **Weergave**:
  - Dark/Light mode toggle (systeem / licht / donker)
  - Taal selectie (Nederlands / English)
- **Beveiliging**:
  - Master password wijzigen (huidig wachtwoord + nieuw + bevestiging)
- **Data**:
  - Export configuratie (JSON backup)
  - Import configuratie
  - Database statistieken (aantal facturen, portalen, etc.)
- **Over**:
  - Versienummer
  - Licentie

---

## 3. Component Architectuur

### 3.1 Layout Structuur

```
<App>
  ├── <ThemeProvider>          # Dark/light mode context
  │   ├── <UnlockPage />      # Als niet ontgrendeld
  │   └── <AppLayout>         # Als ontgrendeld
  │       ├── <Sidebar />     # Vaste navigatie links
  │       ├── <Header />      # Breadcrumbs, theme toggle, scan status
  │       └── <main>
  │           └── <RouterOutlet /> # Pagina content
  │       </main>
  │   </AppLayout>
  └── </ThemeProvider>
</App>
```

### 3.2 State Management -- Zustand

Keuze: **Zustand** boven React Context. Redenen:
- Minder boilerplate dan Context + useReducer
- Betere performance (geen unnecessary re-renders)
- Eenvoudige devtools integratie
- Persist middleware voor lokale state (theme, sidebar collapsed)

**Store structuur**:

```typescript
// stores/app-store.ts
interface AppStore {
  // Auth state
  isUnlocked: boolean;
  unlock: (password: string) => Promise<boolean>;
  lock: () => void;

  // UI state
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;

  // Theme
  theme: 'light' | 'dark' | 'system';
  setTheme: (theme: 'light' | 'dark' | 'system') => void;

  // Scan status
  isScanning: boolean;
  lastScanResult: ScanResult | null;
}
```

### 3.3 Server State -- React Query (TanStack Query)

Voor alle API-data gebruiken we **TanStack Query** (React Query v5):
- Automatische caching en invalidatie
- Loading/error states out of the box
- Optimistic updates voor snelle UX
- Refetch on focus/reconnect

```typescript
// hooks/use-invoices.ts
export function useInvoices(filters: InvoiceFilters) {
  return useQuery({
    queryKey: ['invoices', filters],
    queryFn: () => api.getInvoices(filters),
  });
}

export function useDeleteInvoice() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.deleteInvoice(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['invoices'] }),
  });
}
```

### 3.4 Herbruikbare Componenten (shadcn/ui)

We gebruiken de volgende shadcn/ui componenten als basis:
- **Button** - primaire acties, varianten: default, destructive, outline, ghost
- **Input** - tekstvelden
- **Card** - dashboard kaarten, portal kaarten
- **Table** - factuur tabel
- **Dialog** - bevestigingsdialogen, PDF preview
- **Select** - dropdowns
- **Badge** - status indicators
- **Tabs** - settings secties
- **Toast** - notificaties (scan voltooid, fout, etc.)
- **Form** - formulier wrapper met react-hook-form integratie
- **Skeleton** - loading states
- **Switch** - toggles (SSL, dark mode)
- **Separator** - visuele scheiding
- **Breadcrumb** - navigatie context
- **Progress** - wizard voortgang

---

## 4. Dark/Light Mode

### Implementatie

1. **CSS variabelen** in `index.css`:
```css
@layer base {
  :root {
    --background: 0 0% 100%;
    --foreground: 222.2 84% 4.9%;
    --primary: 221.2 83.2% 53.3%;
    /* ... shadcn/ui standaard variabelen */
  }

  .dark {
    --background: 222.2 84% 4.9%;
    --foreground: 210 40% 98%;
    --primary: 217.2 91.2% 59.8%;
    /* ... */
  }
}
```

2. **Tailwind config** met `darkMode: 'class'`
3. **ThemeProvider** die:
   - `theme` waarde leest uit Zustand store (gepersisteerd in localStorage)
   - `class="dark"` toepast op `<html>` element
   - Bij `system`: luistert naar `prefers-color-scheme` media query
4. **Theme toggle** component in header: icoon (zon/maan) met dropdown (Licht/Donker/Systeem)

---

## 5. Responsief Design

### Aanpak: Desktop-first

Reden: Dit is primair een desktop applicatie (lokaal draaiend). Mobile support is secundair maar wordt wel ondersteund.

### Breakpoints (Tailwind defaults)

| Breakpoint | Min-width | Gebruik |
|---|---|---|
| `sm` | 640px | Kleine tablets |
| `md` | 768px | Tablets |
| `lg` | 1024px | Desktop (sidebar altijd zichtbaar) |
| `xl` | 1280px | Breed desktop |

### Layout gedrag

- **>= lg (1024px)**: Sidebar permanent zichtbaar (250px breed), content scrollt onafhankelijk
- **< lg**: Sidebar verborgen, hamburger menu in header, sidebar opent als overlay
- **Tabellen**: Horizontaal scrollbaar op kleine schermen, of kaartweergave als alternatief
- **Wizard**: Stappen verticaal gestapeld op mobiel, horizontaal op desktop
- **Dashboard kaarten**: Grid dat aanpast (1 kolom mobiel, 2 kolommen tablet, 4 kolommen desktop)

---

## 6. API Integratie

### 6.1 API Client Setup

```typescript
// lib/api.ts
import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000/api/v1',
  headers: { 'Content-Type': 'application/json' },
});

// Interceptor: voeg master password token toe aan elk request
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Interceptor: bij 401 redirect naar unlock
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      useAppStore.getState().lock();
    }
    return Promise.reject(error);
  }
);
```

### 6.2 API Endpoints (verwacht van backend)

| Methode | Endpoint | Beschrijving |
|---|---|---|
| `POST` | `/auth/unlock` | Ontgrendel met master password |
| `POST` | `/auth/setup` | Eerste keer master password instellen |
| `PUT` | `/auth/change-password` | Master password wijzigen |
| `GET` | `/invoices` | Lijst facturen (met filter query params) |
| `GET` | `/invoices/:id` | Factuur details |
| `DELETE` | `/invoices/:id` | Factuur verwijderen |
| `GET` | `/invoices/:id/file` | PDF bestand downloaden |
| `GET` | `/portals` | Lijst portalen |
| `POST` | `/portals` | Nieuw portal aanmaken |
| `GET` | `/portals/:id` | Portal details |
| `PUT` | `/portals/:id` | Portal bijwerken |
| `DELETE` | `/portals/:id` | Portal verwijderen |
| `POST` | `/portals/:id/scan` | Handmatig portal scan triggeren |
| `POST` | `/portals/:id/test` | Portal configuratie testen |
| `GET` | `/email/config` | Huidige email configuratie |
| `PUT` | `/email/config` | Email configuratie bijwerken |
| `POST` | `/email/test` | IMAP verbinding testen |
| `GET` | `/email/mailboxes` | Beschikbare mailboxen ophalen |
| `POST` | `/email/scan` | Handmatig email scan triggeren |
| `GET` | `/email/history` | Scan historie |
| `GET` | `/settings` | Alle instellingen |
| `PUT` | `/settings` | Instellingen bijwerken |
| `GET` | `/settings/stats` | Database statistieken |
| `POST` | `/settings/export` | Configuratie exporteren |
| `POST` | `/settings/import` | Configuratie importeren |
| `GET` | `/scan/status` | Huidige scan status (polling of SSE) |

### 6.3 Realtime Updates

Voor scan-status updates gebruiken we **Server-Sent Events (SSE)**:
- Endpoint: `GET /scan/events`
- Events: `scan_started`, `scan_progress`, `scan_completed`, `scan_error`
- Frontend luistert via `EventSource` API
- Fallback: polling elke 5 seconden op `/scan/status`

---

## 7. UX Flows

### 7.1 Eerste Gebruik (Onboarding)

```
[App openen]
    |
    v
[Master Password aanmaken]
    |-- Wachtwoord invoeren
    |-- Wachtwoord bevestigen
    |-- "Aanmaken" klikken
    |
    v
[Dashboard (leeg)]
    |-- Banner: "Welkom! Configureer je e-mail om te starten"
    |-- Knop: "E-mail configureren" --> Email Config pagina
    |-- Knop: "Portal toevoegen" --> Portal Wizard
```

### 7.2 Email Configuratie Flow

```
[Email Config pagina]
    |
    v
[IMAP gegevens invullen]
    |-- Server, poort, gebruiker, wachtwoord
    |-- "Verbinding testen" klikken
    |
    v
[Test resultaat]
    |-- Succes: mailbox lijst wordt geladen
    |-- Fout: foutmelding met hints (poort, SSL, app-wachtwoord)
    |
    v
[Mailboxen selecteren]
    |-- Checkbox per mailbox
    |
    v
[Scan instellingen]
    |-- Frequentie kiezen
    |-- "Opslaan" klikken
    |
    v
[Eerste scan starten]
    |-- Automatisch of handmatig
    |-- Voortgang zichtbaar in header + dashboard
```

### 7.3 Portal Toevoegen Flow

```
[Portal Management --> "Portal toevoegen"]
    |
    v
[Wizard Stap 1: URL]
    |-- Naam + URL invullen
    |-- "Volgende"
    |
    v
[Wizard Stap 2: Login]
    |-- Credentials invullen
    |-- "Volgende"
    |
    v
[Wizard Stap 3: Navigatie]
    |-- Stappen definiëren om bij facturen te komen
    |-- "Volgende"
    |
    v
[Wizard Stap 4: Download]
    |-- Download selectors configureren
    |-- "Volgende"
    |
    v
[Wizard Stap 5: Test & Bevestig]
    |-- Samenvatting bekijken
    |-- "Testen" klikken
    |-- Bij succes: "Opslaan"
    |-- Bij fout: terug naar relevante stap
```

### 7.4 Factuur Zoeken Flow

```
[Invoice Browser]
    |
    v
[Filters instellen]
    |-- Datum range, leverancier, bron
    |-- Resultaten laden automatisch (debounced)
    |
    v
[Factuur selecteren]
    |-- Klik op rij --> PDF preview modal
    |-- Of: klik op "Open" --> opent PDF in nieuw tabblad
    |-- Of: klik op "Map openen" --> opent Finder/Explorer
```

---

## 8. Formulier Validatie

### Aanpak: react-hook-form + zod

- **react-hook-form**: Performante formulier state management
- **zod**: Schema-gebaseerde validatie met TypeScript inferentie

### Validatieschema's

```typescript
// Email configuratie
const emailConfigSchema = z.object({
  server: z.string().min(1, 'Server is verplicht'),
  port: z.coerce.number().int().min(1).max(65535, 'Ongeldig poortnummer'),
  username: z.string().min(1, 'Gebruikersnaam is verplicht'),
  password: z.string().min(1, 'Wachtwoord is verplicht'),
  useSsl: z.boolean().default(true),
  scanFrequency: z.enum(['15m', '30m', '1h', '4h', 'daily']),
});

// Portal wizard
const portalBaseSchema = z.object({
  name: z.string().min(1, 'Naam is verplicht').max(100),
  url: z.string().url('Ongeldige URL'),
  notes: z.string().max(500).optional(),
});

const portalCredentialsSchema = z.object({
  username: z.string().min(1, 'Gebruikersnaam is verplicht'),
  password: z.string().min(1, 'Wachtwoord is verplicht'),
  twoFactorMethod: z.enum(['none', 'totp', 'sms']).default('none'),
});

// Settings
const settingsSchema = z.object({
  storagePath: z.string().min(1, 'Opslagmap is verplicht'),
  theme: z.enum(['light', 'dark', 'system']),
  language: z.enum(['nl', 'en']),
});

// Master password
const masterPasswordSchema = z.object({
  password: z.string().min(8, 'Minimaal 8 tekens'),
  confirmPassword: z.string(),
}).refine((data) => data.password === data.confirmPassword, {
  message: 'Wachtwoorden komen niet overeen',
  path: ['confirmPassword'],
});
```

### Validatie UX

- Inline validatie: fouten worden per veld getoond zodra het veld is aangeraakt (onBlur)
- Submit validatie: alle fouten worden getoond bij form submit
- Foutberichten in het Nederlands (standaard) of Engels (afhankelijk van taalinstelling)
- Visuele feedback: rode rand + foutmelding onder het veld
- Succesvolle validatie: groene rand (subtiel)

---

## 9. Routing

```typescript
// React Router v6 configuratie
const router = createBrowserRouter([
  {
    path: '/unlock',
    element: <UnlockPage />,
  },
  {
    path: '/',
    element: <AuthGuard><AppLayout /></AuthGuard>,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'email', element: <EmailConfigPage /> },
      { path: 'portals', element: <PortalManagementPage /> },
      { path: 'portals/new', element: <PortalWizardPage /> },
      { path: 'portals/:id/edit', element: <PortalWizardPage /> },
      { path: 'invoices', element: <InvoiceBrowserPage /> },
      { path: 'settings', element: <SettingsPage /> },
    ],
  },
]);
```

`AuthGuard` controleert of de app is ontgrendeld; zo niet, redirect naar `/unlock`.

---

## 10. Dependencies

```json
{
  "dependencies": {
    "react": "^18.3",
    "react-dom": "^18.3",
    "react-router-dom": "^6.20",
    "@tanstack/react-query": "^5.0",
    "zustand": "^4.5",
    "axios": "^1.6",
    "react-hook-form": "^7.49",
    "@hookform/resolvers": "^3.3",
    "zod": "^3.22",
    "date-fns": "^3.0",
    "lucide-react": "^0.300",
    "class-variance-authority": "^0.7",
    "clsx": "^2.1",
    "tailwind-merge": "^2.2"
  },
  "devDependencies": {
    "typescript": "^5.3",
    "vite": "^5.0",
    "@vitejs/plugin-react": "^4.2",
    "tailwindcss": "^3.4",
    "postcss": "^8.4",
    "autoprefixer": "^10.4",
    "@types/react": "^18.2",
    "@types/react-dom": "^18.2"
  }
}
```

---

## 11. Ontwikkelconventies

- **Bestandsnamen**: kebab-case (bijv. `invoice-table.tsx`)
- **Component namen**: PascalCase (bijv. `InvoiceTable`)
- **Hooks**: camelCase met `use` prefix (bijv. `useInvoices`)
- **Types**: PascalCase (bijv. `Invoice`, `Portal`, `EmailConfig`)
- **CSS**: Tailwind utility classes, geen custom CSS tenzij noodzakelijk
- **Imports**: Absoluut pad via `@/` alias (bijv. `import { Button } from '@/components/ui/button'`)
- **Formulieren**: Altijd react-hook-form + zod schema
- **API calls**: Altijd via React Query hooks, nooit direct in componenten

---

## 12. Samenvatting van Architectuurbeslissingen

| Beslissing | Keuze | Reden |
|---|---|---|
| State management | Zustand | Minder boilerplate, betere performance |
| Server state | TanStack Query v5 | Caching, invalidatie, loading states |
| Formulieren | react-hook-form + zod | TypeScript integratie, performant |
| Routing | React Router v6 | Industriestandaard, nested routes |
| HTTP client | Axios | Interceptors, request/response transformatie |
| Iconen | Lucide React | Consistent met shadcn/ui |
| Datum utilities | date-fns | Tree-shakeable, lichtgewicht |
| Responsief | Desktop-first | Primair desktop applicatie |
| Realtime | SSE + polling fallback | Eenvoudiger dan WebSocket voor unidirectioneel |
| Dark mode | Tailwind class strategy | Flexibel, shadcn/ui compatibel |
