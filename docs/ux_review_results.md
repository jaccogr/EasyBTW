# UX Review Resultaten - EasyBTW Architectuurplannen

**Reviewer**: UX_Researcher
**Datum**: 2026-02-07
**Beoordeelde documenten**: backend_plan.md, frontend_plan.md

---

## Samenvatting

De architectuurplannen zijn gedegen en de meeste basisflows zijn goed doordacht. Er zijn echter een aantal significante UX-problemen die moeten worden aangepakt voordat de implementatie begint. De grootste risico's zitten in de **portal wizard** (te technisch voor niet-technische gebruikers), de **email configuratie** (geen presets voor bekende providers), en de **foutmeldingen** (te technisch gedefinieerd in het backend plan).

**Totaal**: 4 BLOCKERs, 7 PROBLEMen, 9 AANDACHTSpunten

---

## 1. Portal Wizard Review

### BLOCKER-1: Scrape-instructies vereisen CSS selectors

**Heuristiek**: H2 (Overeenstemming systeem/echte wereld), H7 (Flexibiliteit)
**Persona's geraakt**: Sanne (freelancer), Mark (ondernemer)

Het backend plan definieert scrape-instructies als JSON met CSS selectors:
```json
{"action": "fill", "selector": "input[name='email']", "value": "{{email}}"}
```

Het frontend plan beschrijft stap 3 en 4 van de wizard als:
- "CSS selector of tekst om te matchen"
- "Hoe facturen te herkennen (CSS selector voor download links/knoppen)"

**Probleem**: Sanne en Mark weten niet wat een CSS selector is. Dit maakt de hele portal wizard onbruikbaar voor hen.

**Aanbeveling**:
1. Bied een bibliotheek van **vooraf geconfigureerde templates** aan voor veelgebruikte portals (Anthropic, OpenAI, KPN, Vodafone, T-Mobile, TransIP, Versio, etc.)
2. Als een gebruiker een template kiest, worden stappen 3 en 4 van de wizard volledig overgeslagen
3. Voor aangepaste portals: overweeg een **visuele recorder** die Playwright in niet-headless modus draait, zodat de gebruiker kan klikken en de app de selectors opneemt
4. Als minimum: bied een "tekst-gebaseerde" selector optie ("Klik op de knop met tekst 'Facturen'") naast CSS selectors, zodat gebruikers geen technische kennis nodig hebben

---

### BLOCKER-2: Geen template-bibliotheek voor bekende portals

**Heuristiek**: H5 (Fouten voorkomen), H7 (Flexibiliteit)
**Persona's geraakt**: Alle drie

Noch het backend plan noch het frontend plan vermeldt een vooraf gevulde bibliotheek van portal-templates. Elke portal moet handmatig worden geconfigureerd.

**Probleem**: De meeste gebruikers gebruiken dezelfde leveranciers (telecomproviders, SaaS-diensten, energiemaatschappijen). Zonder templates moet elke gebruiker dezelfde complexe configuratie uitvoeren.

**Aanbeveling**:
1. Lever mee met de app: een `portal_templates` tabel of JSON-bestand met 10-20 vooraf geconfigureerde portals
2. De wizard begint met "Kies een bekende leverancier" met een zoekbare lijst
3. Bij selectie worden URL, scrape-instructies en leveranciersnaam automatisch ingevuld
4. De gebruiker hoeft alleen credentials in te vullen
5. "Aangepast portal" als optie voor niet-bekende leveranciers

---

### PROBLEEM-1: Portal wizard stap 3 (Navigatie) en stap 4 (Download) zijn te complex

**Heuristiek**: H8 (Esthetisch/minimalistisch), H2 (Echte wereld)
**Persona's geraakt**: Sanne, Mark

Frontend plan beschrijft stap 3 als "Stappen definiëren om bij facturen te komen" met opties als "Klik op element / Navigeer naar URL / Wacht op element". Dit is te abstract voor niet-technische gebruikers.

**Aanbeveling**:
1. Combineer stap 3 en 4 tot een enkele "Instructies" stap
2. Gebruik visuele taal: "Wat moet er gebeuren na het inloggen?" met opties als:
   - "Ga naar een specifieke pagina" (URL invullen)
   - "Klik op een knop of link" (tekst invoeren, niet CSS selector)
   - "Download alle PDF's op de pagina"
3. De wizard wordt: URL -> Credentials -> Instructies -> Test & Bevestig (4 stappen i.p.v. 5)

---

### PROBLEEM-2: Geen "wachtwoord vergeten" en geen waarschuwing bij setup

**Heuristiek**: H5 (Fouten voorkomen), H9 (Foutherkenning)
**Persona's geraakt**: Alle drie

Frontend plan vermeldt: "Geen 'wachtwoord vergeten' flow (lokale app, data is versleuteld)". Dit is technisch correct, maar vanuit UX moet de gebruiker duidelijk gewaarschuwd worden.

**Aanbeveling**:
1. Bij het aanmaken van het master password: een duidelijke waarschuwing tonen: "Let op: als je dit wachtwoord vergeet, kunnen je opgeslagen gegevens niet meer worden ontsleuteld. Bewaar dit wachtwoord op een veilige plek."
2. Optioneel: bied een "onthoud mij" optie voor ontwikkel/test-doeleinden (niet aanbevolen voor productie)

---

## 2. Email Configuratie Review

### BLOCKER-3: Geen presets voor bekende email providers

**Heuristiek**: H5 (Fouten voorkomen), H6 (Herkenning boven herinnering)
**Persona's geraakt**: Sanne, Mark

Zowel het backend als frontend plan beschrijft het email-configuratieformulier als handmatige invoer van IMAP-server, poort, SSL, etc. Het backend plan noemt "Ondersteuning voor Gmail (App Password), Outlook, en generieke IMAP servers" maar definieert geen presets.

**Probleem**: Sanne weet niet wat een IMAP-server is, laat staan welke poort Gmail gebruikt. Mark weet het misschien, maar moet het opzoeken.

**Aanbeveling**:
1. Begin het formulier met "Kies je email provider": Gmail, Outlook/Hotmail, Yahoo, iCloud, Anders
2. Bij selectie van een bekende provider: IMAP server, poort en SSL automatisch invullen
3. Toon alleen "Geavanceerde instellingen" (handmatige invoer) als de gebruiker "Anders" kiest
4. Bij Gmail: toon inline instructie over het aanmaken van een app-wachtwoord (met link naar Google's handleiding)
5. Labels aanpassen: "E-mailadres" i.p.v. "Gebruikersnaam", "Wachtwoord (of app-wachtwoord)" i.p.v. "Wachtwoord"

---

### BLOCKER-4: Geen begeleiding bij Gmail 2FA/App-wachtwoord

**Heuristiek**: H10 (Help en documentatie), H9 (Foutherkenning)
**Persona's geraakt**: Sanne, Mark

Gmail is de meestgebruikte email provider. Bijna alle Gmail-gebruikers hebben 2FA ingeschakeld. IMAP-login met een gewoon wachtwoord werkt dan niet -- er is een app-wachtwoord nodig. Dit wordt niet expliciet behandeld in de flows.

**Probleem**: De meeste gebruikers zullen bij de eerste poging een "Authentication failed" foutmelding krijgen en niet weten hoe ze dit moeten oplossen.

**Aanbeveling**:
1. Bij selectie van Gmail als provider: toon direct een stapsgewijze uitleg over het aanmaken van een app-wachtwoord
2. Bij een mislukte verbinding met Gmail: toon een specifieke foutmelding: "Gebruik je Gmail met 2-stapsverificatie? Je hebt een app-wachtwoord nodig. [Klik hier voor instructies]"
3. Overweeg een visuele stap-voor-stap (1. Ga naar Google Account, 2. Beveiligingsinstellingen, 3. App-wachtwoorden, 4. Genereer wachtwoord)

---

### PROBLEEM-3: Email configuratie is een lang formulier

**Heuristiek**: H8 (Minimalistisch ontwerp)
**Persona's geraakt**: Sanne

Het frontend plan toont een enkel formulier met: server, poort, gebruikersnaam, wachtwoord, SSL toggle, mailbox selectie, scan frequentie, zoektermen, datum bereik. Dit is overweldigend.

**Aanbeveling**:
1. Verdeel in stappen: (1) Provider kiezen, (2) Inloggen, (3) Mappen selecteren, (4) Scan-instellingen
2. Of: gebruik progressive disclosure -- toon eerst alleen provider + credentials, en ontvouw de rest na een succesvolle verbindingstest
3. Scan-instellingen (frequentie, zoektermen) kunnen standaardwaarden krijgen en naar de Settings pagina verplaatst worden

---

## 3. Onboarding/Eerste Gebruik Review

### PROBLEEM-4: Onboarding wizard mist in frontend plan

**Heuristiek**: H1 (Zichtbaarheid), H10 (Help)
**Persona's geraakt**: Alle drie

Het backend plan beschrijft een "Eerste Setup Flow" met 4 stappen (master password, opslagmap, email, portal). Het frontend plan beschrijft het unlock-scherm en een "leeg dashboard" met banners. Er is geen echte onboarding wizard gedefinieerd.

**Probleem**: Na het aanmaken van het master password wordt de gebruiker op een leeg dashboard gedropt met een banner. Dit is minder geleid dan een wizard.

**Aanbeveling**:
1. Implementeer een daadwerkelijke onboarding wizard (modal of fullscreen) met stappen:
   - Welkom + uitleg wat de app doet
   - Opslagmap kiezen (met standaard suggestie, bijv. ~/Facturen)
   - Email koppelen (optioneel, kan overgeslagen worden)
   - Klaar! met samenvatting
2. Het dashboard toont daarna contextuele tips bij lege secties

---

## 4. Dashboard Review

### AANDACHT-1: Statistieken bovenaan zijn mogelijk leeg bij nieuw gebruik

**Heuristiek**: H1 (Zichtbaarheid)
**Persona's geraakt**: Alle drie

De statistiekkaarten (totaal facturen, vandaag opgehaald, actieve portalen) zijn zinloos bij eerste gebruik. "0 facturen deze maand" is niet motiverend.

**Aanbeveling**: Bij lege staat: vervang statistiekkaarten door een "Aan de slag" sectie met directe acties (email configureren, portal toevoegen). Toon statistieken pas zodra er data is.

---

### AANDACHT-2: "Scan nu" knop mist context

**Heuristiek**: H1 (Zichtbaarheid), H3 (Gebruikerscontrole)

De dashboard heeft een "Scan nu" knop. Het is onduidelijk wat deze doet: scant deze alleen email? Of ook portals?

**Aanbeveling**: Maak twee aparte acties: "Email scannen" en "Portals ophalen", of toon een dropdown bij "Scan nu" met opties. Toon na klikken een toast/banner met "Email scan gestart..." met de mogelijkheid om te annuleren.

---

## 5. Foutmeldingen Review (Backend)

### PROBLEEM-5: Backend definieert technische exceptions zonder gebruiksvriendelijke berichten

**Heuristiek**: H9 (Foutherkenning, diagnose, herstel)
**Persona's geraakt**: Alle drie

Het backend plan definieert exceptions als `CredentialError`, `EmailConnectionError`, `ScraperError`, `InvoiceProcessingError` met HTTP status codes. Er is geen mapping naar gebruiksvriendelijke berichten.

**Aanbeveling**:
1. Definieer voor elke exception een `user_message` en `user_action` veld in de JSON response:
```json
{
  "error_code": "EMAIL_AUTH_FAILED",
  "user_message": "Inloggen op de mailserver is mislukt.",
  "user_action": "Controleer je e-mailadres en wachtwoord. Gebruik je Gmail? Dan heb je mogelijk een app-wachtwoord nodig.",
  "technical_detail": "IMAP authentication failed for user@gmail.com"
}
```
2. De frontend toont `user_message` + `user_action` aan de gebruiker
3. `technical_detail` wordt alleen getoond als de gebruiker op "Details" klikt (voor gevorderde gebruikers/debugging)

---

### PROBLEEM-6: Scrape foutmeldingen zijn onvoldoende gespecificeerd

**Heuristiek**: H9 (Foutherkenning)
**Persona's geraakt**: Mark, Linda

Het backend plan noemt "Bij fout: screenshot maken voor debugging" maar geen specifieke foutberichten per stap. Als stap 3 faalt, weet de gebruiker niet waarom.

**Aanbeveling**:
1. Definieer specifieke foutberichten per actie-type:
   - `fill` faalt: "Kan het invoerveld niet vinden op de pagina. Mogelijk is de website gewijzigd."
   - `click` faalt: "Kan de knop/link niet vinden. Mogelijk is de website gewijzigd."
   - `wait_for` timeout: "De pagina laadde niet op tijd. Probeer het later opnieuw."
   - `download_pdf` faalt: "Geen downloadbare facturen gevonden."
2. Toon bij een mislukte scrape: welke stap is mislukt, wat er verwacht werd, en wat de gebruiker kan doen

---

## 6. Bestandsnaamgeving Review

### AANDACHT-3: Duplicaatafhandeling niet genoeg uitgelegd aan gebruiker

**Heuristiek**: H1 (Zichtbaarheid)

Backend plan: "Bij duplicaat: YYYYMMDD Leverancier (2).pdf". Wordt dit aan de gebruiker gecommuniceerd?

**Aanbeveling**: Toon in de Invoice Browser kolom een indicatie als er duplicaten zijn. Toon bij het ophalen: "2 facturen gevonden van Bol.com op 03-01-2026, opgeslagen als 20260103 Bol.com.pdf en 20260103 Bol.com (2).pdf"

---

### AANDACHT-4: Leveranciersnaam herkenning kan falen

**Heuristiek**: H9 (Foutherkenning)

Backend plan: leveranciersnaam wordt uit PDF gehaald of als fallback uit de email-afzender. Dit kan incorrecte of onherkenbare namen opleveren.

**Aanbeveling**: Toon in de Invoice Browser de mogelijkheid om de leveranciersnaam handmatig te corrigeren. Na correctie: onthoud de mapping (afzender X = Leverancier Y) voor toekomstige facturen.

---

## 7. Dark/Light Mode Review

### AANDACHT-5: Theme toggle positie

**Heuristiek**: H4 (Consistentie)

Frontend plan plaatst de theme toggle in de header. Dit is prima, maar controleer dat het icoon (zon/maan) ook werkt in het unlock-scherm (voor het inloggen).

**Aanbeveling**: Theme toggle ook beschikbaar maken op het unlock-scherm, zodat de gebruiker direct de voorkeursmodus kan instellen.

---

### AANDACHT-6: System theme niet vermeld bij eerste gebruik

**Heuristiek**: H6 (Herkenning)

De standaard theme-instelling is niet duidelijk gedefinieerd. Is het "system" by default?

**Aanbeveling**: Default naar `system` (volg OS-instelling). Vermeld dit expliciet in het plan.

---

## 8. Navigatie en Layout Review

### AANDACHT-7: Sidebar navigatie items

**Heuristiek**: H4 (Consistentie), H6 (Herkenning)

Het frontend plan definieert 6 pagina's maar specificeert niet de exacte sidebar-items en hun iconen/labels.

**Aanbeveling**:
Sidebar items (van boven naar beneden):
1. Dashboard (home icoon) -- "Overzicht"
2. Facturen (file icoon) -- "Facturen"
3. Email (mail icoon) -- "Email"
4. Portals (globe icoon) -- "Portals"
5. Instellingen (settings icoon) -- "Instellingen"

Gebruik korte, duidelijke labels. Geen "Email Configuratie" maar "Email". Geen "Portal Management" maar "Portals".

---

### AANDACHT-8: Breadcrumbs in wizard

**Heuristiek**: H1 (Zichtbaarheid), H3 (Gebruikerscontrole)

Het frontend plan noemt breadcrumbs in de header, maar het is onduidelijk of de wizard ook breadcrumbs heeft naast de stappenbalk.

**Aanbeveling**: In de wizard: toon "Portals > Nieuw portal" als breadcrumb in de header. De stappenbalk (1-2-3-4-5) is de primaire navigatie binnen de wizard. Zorg dat de gebruiker via de breadcrumb terug kan naar het portal-overzicht (met bevestiging als er onopgeslagen wijzigingen zijn).

---

## 9. Toegankelijkheid Review

### PROBLEEM-7: Toegankelijkheid niet expliciet genoemd in frontend plan

**Heuristiek**: Toegankelijkheid (WCAG 2.1 AA)
**Persona's geraakt**: Alle (potentieel)

Het frontend plan noemt geen ARIA-attributen, keyboard navigatie, schermlezer-ondersteuning, of focus management.

**Aanbeveling**:
1. Voeg toe aan het plan: alle formulieren moeten labels hebben (niet alleen placeholders)
2. De wizard moet focus naar de eerste input van elke stap verplaatsen
3. Status badges moeten naast kleur ook tekst/icoon gebruiken
4. Modale dialogen moeten focus trapping hebben
5. De factuur-tabel moet keyboard-navigeerbaar zijn
6. shadcn/ui componenten bieden goede basis -- zorg dat ze niet worden overschreven op een manier die toegankelijkheid breekt

---

## 10. Overige Aandachtspunten

### AANDACHT-9: Meerdere email accounts (backend) vs. enkel account (frontend)

Het backend plan ondersteunt meerdere email configuraties (`email_configs` tabel met meerdere records). Het frontend plan beschrijft een enkel email-configuratieformulier. Dit is inconsistent.

**Aanbeveling**: Maak in fase 1 een bewuste keuze: ondersteun je meerdere email accounts of niet? Als ja: de frontend heeft een lijst/tabel van accounts nodig met "Toevoegen" en "Verwijderen" acties. Als nee: vereenvoudig het database schema. Aanbeveling: ondersteun meerdere accounts (belangrijk voor Linda de boekhouder), maar maak het toevoegen eenvoudig met een "Email account toevoegen" knop.

---

## Prioritering van Bevindingen

### Must Fix (voor implementatie start)

| # | Type | Beschrijving |
|---|------|-------------|
| BLOCKER-1 | Portal Wizard | CSS selectors zijn onbruikbaar voor niet-technische gebruikers |
| BLOCKER-2 | Portal Wizard | Geen template-bibliotheek voor bekende portals |
| BLOCKER-3 | Email Config | Geen presets voor bekende email providers |
| BLOCKER-4 | Email Config | Geen begeleiding bij Gmail 2FA/App-wachtwoord |

### Should Fix (tijdens implementatie)

| # | Type | Beschrijving |
|---|------|-------------|
| PROBLEEM-1 | Portal Wizard | Stap 3+4 te complex, combineren tot 1 stap |
| PROBLEEM-2 | Onboarding | Geen waarschuwing bij master password setup |
| PROBLEEM-3 | Email Config | Lang formulier, progressieve disclosure nodig |
| PROBLEEM-4 | Onboarding | Geen echte onboarding wizard |
| PROBLEEM-5 | Backend | Foutmeldingen te technisch |
| PROBLEEM-6 | Backend | Scrape foutmeldingen niet gespecificeerd |
| PROBLEEM-7 | Frontend | Toegankelijkheid niet benoemd |

### Nice to Have (na eerste release)

| # | Type | Beschrijving |
|---|------|-------------|
| AANDACHT-1 | Dashboard | Lege statistieken bij nieuw gebruik |
| AANDACHT-2 | Dashboard | "Scan nu" knop mist context |
| AANDACHT-3 | Bestandsnaam | Duplicaatcommunicatie |
| AANDACHT-4 | Bestandsnaam | Leveranciernaam correctie |
| AANDACHT-5 | Theme | Toggle ook op unlock-scherm |
| AANDACHT-6 | Theme | Default naar system |
| AANDACHT-7 | Navigatie | Sidebar items specificeren |
| AANDACHT-8 | Navigatie | Breadcrumbs in wizard |
| AANDACHT-9 | Architectuur | Multi-account inconsistentie backend/frontend |

---

## Advocaat van de Duivel: Wat Gaat Er Mis?

### Scenario 1: Sanne probeert haar Gmail te koppelen
Ze opent de app, maakt een master password aan, ziet "Email configureren". Ze vult "imap.gmail.com" in (als ze dat al weet), haar email en wachtwoord. Klik "Test verbinding". **FOUT**: "Authentication failed". Sanne heeft 2FA aan en weet niet wat een app-wachtwoord is. Ze sluit de app en komt nooit meer terug.

**Voorkom dit met**: BLOCKER-3 en BLOCKER-4.

### Scenario 2: Mark wil zijn hostingprovider toevoegen
Mark start de portal wizard. URL invullen, credentials invullen, dan stap 3: "Definieer navigatie-stappen". Hij ziet een dropdown met "Klik op element" en een veld "CSS selector". Mark weet niet wat dit is. Hij probeert "Facturen" in te typen maar het werkt niet. Hij geeft op.

**Voorkom dit met**: BLOCKER-1 en BLOCKER-2.

### Scenario 3: Linda configureert de app voor een klant
Linda wil 3 email accounts toevoegen (Gmail zakelijk, Outlook, en een eigen domein). De frontend toont maar 1 email-configuratieformulier. Ze kan maar 1 account koppelen. Ze moet de app voor elke klant apart draaien.

**Voorkom dit met**: AANDACHT-9 (markeer als PROBLEEM als meerdere accounts in scope zijn).

### Scenario 4: Een portal wijzigt hun website
Anthropic vernieuwt hun factuurpagina. De scrape-instructies werken niet meer. De gebruiker krijgt: "ScraperError: Timeout waiting for selector". De gebruiker weet niet hoe dit op te lossen.

**Voorkom dit met**: PROBLEEM-6 en een melding als "De website van Anthropic lijkt gewijzigd. De automatische ophaling werkt niet meer. Neem contact op met [support/community] of pas de instructies aan."

### Scenario 5: Vergeten master password
Na 2 maanden niet gebruikt te hebben, vergeet Sanne haar master password. Al haar geconfigureerde email-instellingen en portal-credentials zijn versleuteld. Er is geen herstel mogelijk. Alles opnieuw instellen.

**Voorkom dit met**: PROBLEEM-2 (duidelijke waarschuwing bij setup).
