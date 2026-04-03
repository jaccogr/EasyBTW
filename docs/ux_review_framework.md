# UX Review Framework - EasyBTW

## 1. Doel van dit framework

Dit document beschrijft de heuristieken, persona's, aandachtspunten en checklists die worden gebruikt om alle architectuurplannen, UI-ontwerpen en gebruikersflows van EasyBTW te beoordelen. Het doel is om te garanderen dat de applicatie bruikbaar is voor niet-technische gebruikers die hun factuurbeheer willen automatiseren.

---

## 2. Nielsen's 10 Usability Heuristics - Toegepast op EasyBTW

### H1: Zichtbaarheid van systeemstatus
- **Toepassing**: Wanneer de app emails scant, portals scraped, of PDF's opslaat moet de gebruiker altijd weten wat er gebeurt.
- **Concrete check**: Is er een voortgangsindicator bij het scannen van een mailbox? Ziet de gebruiker dat een portal-scrape bezig is? Wordt een succesvolle opslag bevestigd?
- **Risico bij EasyBTW**: Scraping kan lang duren. Als er geen feedback is, denkt de gebruiker dat de app vastloopt.

### H2: Overeenstemming tussen systeem en echte wereld
- **Toepassing**: De app moet taal gebruiken die past bij het domein van de gebruiker (facturen, leveranciers, bijlagen), niet bij het technische domein (IMAP, scraper, headless browser).
- **Concrete check**: Worden IMAP-instellingen uitgelegd in begrijpelijke taal? Staat er "Inkomende mailserver" in plaats van "IMAP host"? Wordt "scrape-script" vermeden in de UI?
- **Risico bij EasyBTW**: Technische termen als "Playwright", "headless browser", "IMAP poort 993" kunnen gebruikers afschrikken.

### H3: Gebruikerscontrole en vrijheid
- **Toepassing**: Gebruiker moet acties kunnen ongedaan maken of annuleren.
- **Concrete check**: Kan een lopende email-scan worden geannuleerd? Kan een per ongeluk verwijderde portal worden hersteld? Kan een fout geconfigureerde email opnieuw worden ingesteld?
- **Risico bij EasyBTW**: Als credentials verkeerd zijn ingevoerd en de app een onduidelijke foutmelding geeft, raakt de gebruiker vast.

### H4: Consistentie en standaarden
- **Toepassing**: Dezelfde acties moeten overal hetzelfde eruitzien en werken.
- **Concrete check**: Zijn knoppen, formulieren en navigatie consistent in dark en light mode? Wordt dezelfde terminologie gebruikt in de hele app? Zijn iconen consistent?
- **Risico bij EasyBTW**: Dark/light mode kan leiden tot inconsistenties als kleuren niet goed worden getest.

### H5: Fouten voorkomen
- **Toepassing**: Het ontwerp moet fouten voorkomen voordat ze optreden.
- **Concrete check**: Wordt de email-configuratie gevalideerd voordat de gebruiker opslaat? Worden bekende IMAP-instellingen voor populaire providers vooraf ingevuld? Wordt de opslagmap gevalideerd (schrijfrechten, bestaand pad)?
- **Risico bij EasyBTW**: Email-configuratie (IMAP host, poort, SSL) is foutgevoelig. Vooraf ingevulde templates voor Gmail, Outlook etc. zijn essentieel.

### H6: Herkenning boven herinnering
- **Toepassing**: De gebruiker hoeft niet te onthouden hoe dingen werken.
- **Concrete check**: Zijn recent gescande facturen zichtbaar op een dashboard? Worden portal-configuraties met duidelijke labels getoond? Is er een overzicht van alle geconfigureerde bronnen?
- **Risico bij EasyBTW**: Als de gebruiker elke keer opnieuw moet zoeken hoe een portal is geconfigureerd, is de app niet bruikbaar.

### H7: Flexibiliteit en efficiency
- **Toepassing**: Zowel beginners als gevorderde gebruikers moeten efficient kunnen werken.
- **Concrete check**: Is er een "snel toevoegen" voor bekende portals (Anthropic, OpenAI, telecom)? Kan een gevorderde gebruiker handmatig scrape-instructies aanpassen? Zijn er sneltoetsen voor veelgebruikte acties?
- **Risico bij EasyBTW**: De app bedient zowel freelancers die "het gewoon werkend willen" als boekhouders die meer controle willen.

### H8: Esthetisch en minimalistisch ontwerp
- **Toepassing**: Geen overbodige informatie op het scherm.
- **Concrete check**: Zijn formulieren niet overladen? Wordt geavanceerde configuratie verborgen achter een "Geavanceerd" toggle? Is het dashboard overzichtelijk?
- **Risico bij EasyBTW**: Email-configuratie heeft veel velden (host, poort, SSL, gebruikersnaam, wachtwoord, map). Dit moet stapsgewijs worden aangeboden.

### H9: Foutherkenning, diagnose en herstel
- **Toepassing**: Foutmeldingen moeten duidelijk het probleem benoemen en een oplossing bieden.
- **Concrete check**: Zegt een foutmelding "Kan geen verbinding maken met de mailserver. Controleer of het adres en poortnummer kloppen." in plaats van "IMAP connection refused"? Wordt bij een mislukte scrape uitgelegd wat er misgaat?
- **Risico bij EasyBTW**: Technische fouten van IMAP, Playwright en PDF-verwerking moeten vertaald worden naar begrijpelijke taal.

### H10: Help en documentatie
- **Toepassing**: Contextuele hulp waar nodig.
- **Concrete check**: Is er een tooltip bij "IMAP poort" die uitlegt wat het is? Is er een helppagina met veelgestelde vragen? Zijn er inline instructies bij de portal wizard?
- **Risico bij EasyBTW**: Zonder goede inline help is de email-configuratie een struikelblok voor veel gebruikers.

---

## 3. Gebruikerspersona's

### Persona 1: Sanne - De Freelance Ontwerper
- **Leeftijd**: 34
- **Technisch niveau**: Basis - kan apps installeren, maar weet niet wat IMAP is
- **Context**: Werkt als freelance grafisch ontwerper, heeft 5-10 leveranciers per maand
- **Doel**: Facturen automatisch opslaan zodat ze niet meer handmatig in haar email hoeft te zoeken voor de boekhouder
- **Frustratie**: "Ik wil gewoon dat het werkt. Ik wil niet weten wat een IMAP-poort is."
- **Criteria voor succes**: Sanne kan binnen 5 minuten haar Gmail koppelen en facturen laten ophalen, zonder technische kennis

### Persona 2: Mark - De Kleine Ondernemer
- **Leeftijd**: 48
- **Technisch niveau**: Gemiddeld - kan computers bedienen maar is geen developer
- **Context**: Heeft een klein webshopbedrijf, ontvangt facturen van 20+ leveranciers via email en portals (hosting, telecom, SaaS tools)
- **Doel**: Al zijn facturen op een plek, met nette naamgeving, zodat zijn boekhouder ze makkelijk kan verwerken
- **Frustratie**: "Ik vergeet altijd facturen te downloaden van die portals. Tegen de tijd dat ik het doorheb is de deadline van de belastingaangifte al bijna."
- **Criteria voor succes**: Mark kan portals toevoegen voor zijn belangrijkste leveranciers en snapt de bestandsnaamgeving (YYYYMMDD Leverancier.pdf)

### Persona 3: Linda - De Boekhouder
- **Leeftijd**: 41
- **Technisch niveau**: Gemiddeld-hoog - werkt dagelijks met administratiesoftware
- **Context**: Doet de boekhouding voor 15 kleine ondernemers, ontvangt facturen van klanten op verschillende manieren
- **Doel**: Efficient facturen verzamelen voor meerdere klanten, goed georganiseerd
- **Frustratie**: "Elke klant heeft weer een andere manier van facturen aanleveren. Ik wil een systeem dat orde schept."
- **Criteria voor succes**: Linda begrijpt de app snel, kan meerdere emailaccounts en portals beheren, en kan de opgeslagen facturen makkelijk terugvinden

---

## 4. Specifieke Aandachtspunten voor EasyBTW

### 4.1 Portal Wizard - Website/Portal Toevoegen
**Kritieke vraag**: Hoe eenvoudig is het om een nieuwe website/portal toe te voegen?

Aandachtspunten:
- [ ] Is er een stapsgewijze wizard (niet een lang formulier)?
- [ ] Zijn er vooraf geconfigureerde templates voor bekende portals (Gmail, KPN, Vodafone, Anthropic, OpenAI)?
- [ ] Hoeft de gebruiker GEEN technische scrape-instructies in te vullen voor bekende portals?
- [ ] Is het duidelijk wat elk veld betekent (met tooltips of inline uitleg)?
- [ ] Wordt de portal-URL gevalideerd voordat de gebruiker verder gaat?
- [ ] Kan de gebruiker de portal testen na het toevoegen ("Test verbinding" knop)?
- [ ] Wordt er duidelijk feedback gegeven bij een succesvolle of mislukte test?

### 4.2 Scrape-instructies Begrijpelijkheid
**Kritieke vraag**: Begrijpt een niet-technische gebruiker de scrape-instructies?

Aandachtspunten:
- [ ] Worden scrape-instructies verborgen voor gebruikers die een template kiezen?
- [ ] Als custom scraping nodig is: is er een visuele editor of alleen een code-veld?
- [ ] Wordt er uitgelegd wat "scrape-instructies" zijn in lekentaal?
- [ ] Is er een "record" functie die de gebruiker door de portal laat navigeren terwijl stappen worden opgenomen?
- [ ] Zijn er voorbeelden beschikbaar die de gebruiker kan bekijken?
- [ ] **Rode vlag**: Als de gebruiker CSS selectors of XPath moet invullen, is de app NIET geschikt voor Sanne en Mark

### 4.3 Email Configuratie
**Kritieke vraag**: Is de email configuratie duidelijk?

Aandachtspunten:
- [ ] Zijn er presets voor bekende providers (Gmail, Outlook, Yahoo)?
- [ ] Wordt bij een preset de IMAP host, poort en SSL automatisch ingevuld?
- [ ] Zijn technische termen vertaald naar begrijpelijke labels?
  - "IMAP server" -> "Inkomende mailserver"
  - "Poort" -> wordt automatisch ingevuld en alleen getoond onder "Geavanceerd"
  - "SSL/TLS" -> wordt automatisch gekozen en alleen getoond onder "Geavanceerd"
- [ ] Is er een "Test verbinding" knop die direct feedback geeft?
- [ ] Wordt er specifiek uitgelegd hoe je een app-wachtwoord aanmaakt voor Gmail (2FA)?
- [ ] Is de foutmelding bij een mislukte verbinding specifiek en helpend?

### 4.4 Foutmeldingen
**Kritieke vraag**: Zijn foutmeldingen begrijpelijk?

Beoordelingscriteria voor elke foutmelding:
- [ ] Is de fout in begrijpelijke taal geschreven (geen stack traces, geen technische codes)?
- [ ] Wordt er een mogelijke oorzaak benoemd?
- [ ] Wordt er een concrete actie gesuggereerd om het probleem op te lossen?
- [ ] Is de toon behulpzaam en niet beschuldigend ("Er ging iets mis" in plaats van "Fout")?

Specifieke foutscenario's om te testen:
| Scenario | Slechte melding | Goede melding |
|----------|----------------|---------------|
| IMAP login mislukt | "Authentication failed" | "Inloggen op de mailserver is mislukt. Controleer je e-mailadres en wachtwoord. Gebruik je Gmail met 2-stapsverificatie? Dan heb je een app-wachtwoord nodig." |
| Portal scrape mislukt | "Timeout error" | "Het ophalen van facturen van [leverancier] is mislukt. De website reageert niet. Probeer het later opnieuw of controleer of de website bereikbaar is." |
| Opslagmap niet beschikbaar | "Permission denied: /path" | "De gekozen opslagmap is niet beschikbaar. Controleer of de map bestaat en of je er bestanden in mag opslaan." |
| PDF niet gevonden in email | "No attachment found" | "In deze email is geen PDF-bijlage gevonden. Mogelijk is de factuur als link bijgevoegd in plaats van als bijlage." |

### 4.5 Bestandsnaamgeving
**Kritieke vraag**: Is de naamgevingsconventie logisch voor de gebruiker?

Aandachtspunten:
- [ ] Wordt het formaat `YYYYMMDD Leverancier.pdf` uitgelegd bij de eerste configuratie?
- [ ] Wordt een voorbeeld getoond ("20260103 Bol.com.pdf")?
- [ ] Kan de gebruiker een preview zien van hoe bestanden worden opgeslagen?
- [ ] Wat gebeurt er bij duplicaten? Wordt dit duidelijk gecommuniceerd?
- [ ] Is de leveranciersnaam herkenbaar (niet een technische ID of URL)?

---

## 5. Gebruikersflows - Kritische Paden

### Flow 1: Eerste Configuratie (Onboarding)
1. App openen -> Master password instellen
2. Email account koppelen
3. Opslagmap kiezen
4. Eerste scan uitvoeren
5. Resultaten bekijken

**Beoordeel**: Kan Sanne (persona 1) dit zonder hulp voltooien?

### Flow 2: Portal Toevoegen
1. Dashboard -> "Portal toevoegen"
2. Bekende portal kiezen OF handmatig configureren
3. Inloggegevens invullen
4. Portal testen
5. Automatische ophaling instellen

**Beoordeel**: Kan Mark (persona 2) dit voor zijn hosting provider?

### Flow 3: Dagelijks Gebruik
1. App openen -> Dashboard met overzicht
2. Nieuwe facturen bekijken
3. Status van recente scans bekijken
4. Handmatig een scan starten (indien gewenst)

**Beoordeel**: Is dit efficient genoeg voor Linda (persona 3) die dit voor 15 klanten doet?

### Flow 4: Fout Oplossen
1. Melding ontvangen dat een scan is mislukt
2. Oorzaak begrijpen
3. Probleem oplossen (credentials updaten, instellingen aanpassen)
4. Opnieuw proberen

**Beoordeel**: Kan Sanne dit zelf oplossen zonder technische kennis?

---

## 6. Toegankelijkheids-checklist (WCAG 2.1 AA)

### Waarneembaar
- [ ] Alle afbeeldingen en iconen hebben alt-tekst
- [ ] Kleurcontrast voldoet aan minimaal 4.5:1 voor tekst (zowel dark als light mode)
- [ ] Informatie wordt niet alleen door kleur overgebracht (bijv. status ook met icoon/tekst)
- [ ] Tekst is schaalbaar tot 200% zonder verlies van functionaliteit
- [ ] Focus-indicatoren zijn duidelijk zichtbaar

### Bedienbaar
- [ ] Alle functionaliteit is bereikbaar via toetsenbord
- [ ] Tab-volgorde is logisch en voorspelbaar
- [ ] Geen toetsenbord-traps (focus kan niet "vast" komen te zitten)
- [ ] Formuliervelden hebben duidelijke labels (niet alleen placeholders)
- [ ] Knoppen hebben beschrijvende tekst (niet alleen iconen)

### Begrijpelijk
- [ ] Taal van de pagina is ingesteld (lang="nl")
- [ ] Formuliervelden hebben duidelijke foutmeldingen naast het veld
- [ ] Verplichte velden zijn gemarkeerd
- [ ] Consistente navigatie op alle pagina's
- [ ] Wachtwoordvelden hebben toggle voor zichtbaarheid

### Robuust
- [ ] Correcte HTML-semantiek (headings, landmarks, aria-labels)
- [ ] Formulieren gebruiken correcte input types (email, password, url, number)
- [ ] ARIA-attributen zijn correct toegepast waar nodig
- [ ] Werkt met screenreaders (VoiceOver op macOS)

---

## 7. Dark/Light Mode Specifieke Checks

- [ ] Alle tekst is leesbaar in beide modes
- [ ] Formuliervelden hebben zichtbare randen in beide modes
- [ ] Placeholder tekst is leesbaar in beide modes
- [ ] Statusbadges (succes/fout/waarschuwing) zijn onderscheidbaar in beide modes
- [ ] Scrollbars en selecties zijn zichtbaar in beide modes
- [ ] Hover en focus states werken in beide modes
- [ ] De mode-wisseling is instant en flikkert niet
- [ ] De voorkeur van het OS wordt standaard overgenomen (prefers-color-scheme)

---

## 8. Review Scoringssysteem

Elk onderdeel van het plan wordt beoordeeld op een schaal:

| Score | Betekenis | Actie |
|-------|-----------|-------|
| OK | Voldoet aan de heuristiek | Geen actie nodig |
| AANDACHT | Klein probleem, niet blokkerend | Opnemen als verbetersuggestie |
| PROBLEEM | Significant UX probleem | Moet worden aangepakt voor implementatie |
| BLOCKER | Maakt de app onbruikbaar voor een persona | Moet worden opgelost voordat ontwikkeling begint |

---

## 9. Review Procedure

1. Lees het volledige plan (backend_plan.md of frontend_plan.md)
2. Loop elk onderdeel langs de 10 heuristieken
3. Test elk kritisch pad tegen alle 3 persona's
4. Controleer de toegankelijkheids-checklist
5. Controleer de dark/light mode checks
6. Documenteer bevindingen met score, beschrijving en aanbeveling
7. Lever review op als ux_review_results.md
