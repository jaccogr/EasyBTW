# UX Feedback - EasyBTW

**Datum**: 2026-02-08
**Reviewer**: UX_Researcher (Fase 3)
**Bron**: 21 screenshots (14 desktop, 7 mobile) + live app test

---

## 1. Dashboard toont altijd hardcoded "Delta Mobiel" melding

**Waar**: Dashboard - na klikken op "Alles ophalen"
**Probleem**: Na elke "Alles ophalen" actie verschijnt een toast met "Let op: Delta Mobiel moet je zelf nog downloaden via de Delta Mobiel App." Dit is hardcoded in `MANUAL_REMINDERS` en verschijnt voor alle gebruikers, ook als ze geen Delta Mobiel klant zijn. Dit is verwarrend en ondermijnt het vertrouwen in de app ("kent deze app mij niet?").
**Oplossing**: Verwijder de hardcoded `MANUAL_REMINDERS` array uit `dashboard.tsx`. Als handmatige herinneringen nodig zijn, koppel ze dan aan daadwerkelijk geconfigureerde portals (bijv. een `manual_reminder` veld per portal in de database). Toon de melding alleen als de gebruiker dat specifieke portal heeft ingesteld.
**Impact**: Hoog

## 2. Ontgrendelen toont geen foutmelding bij verkeerd wachtwoord

**Waar**: Unlock pagina (`/unlock`)
**Probleem**: Bij het invoeren van een verkeerd wachtwoord lijkt er niets te gebeuren. Het wachtwoordveld wordt leeggemaakt maar er verschijnt geen zichtbare foutmelding. De code bevat wel een `setError(...)` call en een error-div, maar in de live test was de fout niet zichtbaar -- het formulier reset zich zonder duidelijke feedback. De gebruiker weet niet of het wachtwoord fout was, de server niet bereikbaar is, of iets anders mis ging.
**Oplossing**: Zorg dat de foutmelding ("Onjuist wachtwoord. Controleer je invoer en probeer opnieuw.") betrouwbaar zichtbaar wordt na een mislukte poging. Test of `react-hook-form` het formulier niet onbedoeld reset waardoor de error state verloren gaat. Overweeg ook het wachtwoordveld niet leeg te maken bij een fout, zodat de gebruiker een typfout kan corrigeren.
**Impact**: Hoog

## 3. "Aan de slag" cards verdwijnen te snel van het dashboard

**Waar**: Dashboard
**Probleem**: De "Aan de slag" sectie met de drie setup-cards (Opslagmap, Email, Portal) verdwijnt zodra er 1 factuur of 1 actief portal/email account is. Op dat moment switcht het dashboard naar statistiek-kaarten. Het probleem: een gebruiker die net begint heeft waarschijnlijk een opslagmap en 1 email ingesteld, maar wil misschien ook nog een portal toevoegen. De "Aan de slag" cards zijn dan al verdwenen. De gebruiker moet zelf uitvogelen via het menu hoe portals toe te voegen.
**Oplossing**: Toon de "Aan de slag" sectie zolang niet alle drie de stappen zijn voltooid (opslagmap + minimaal 1 email + minimaal 1 portal). Of voeg een compactere "setup nog niet compleet" banner toe boven de statistieken die linkt naar de ontbrekende stappen.
**Impact**: Middel

## 4. Email configuratie mist uitleg over "App-specifiek wachtwoord"

**Waar**: Email configuratie pagina + onboarding wizard stap 2
**Probleem**: Bij het toevoegen van een Gmail account staat er alleen "Wachtwoord" als label. De meeste Gmail gebruikers hebben 2FA aan en moeten een app-specifiek wachtwoord aanmaken, niet hun gewone wachtwoord gebruiken. De placeholder hint in de onboarding zegt wel "App-specifiek wachtwoord" als Gmail geselecteerd is, maar er is geen uitleg wat dat is of hoe je dat aanmaakt. Op de aparte Email pagina mist zelfs die placeholder. Het `help_text` veld van providers wordt wel getoond als het bestaat, maar het is onduidelijk of dit daadwerkelijk ingevuld is voor Gmail.
**Oplossing**: Voeg voor Gmail (en eventueel andere providers met 2FA) een duidelijke help-tekst toe die uitlegt: (1) dat je een app-specifiek wachtwoord nodig hebt, (2) hoe je dat aanmaakt (link naar Google's instructiepagina). Zorg dat deze help-tekst zowel in de onboarding wizard als op de Email configuratie pagina verschijnt wanneer Gmail geselecteerd wordt.
**Impact**: Middel

## 5. Instellingen pagina mist "Opslaan" knop voor scan- en weergave-instellingen

**Waar**: Instellingen pagina (`/settings`)
**Probleem**: De Opslag sectie heeft een duidelijke "Opslaan" knop, maar de secties Scannen (Modus, Periode) en Weergave (Thema, Taal) hebben geen zichtbare opslaan-knop. Het is onduidelijk of wijzigingen in deze secties automatisch worden opgeslagen of dat de gebruiker iets moet doen. Als de gebruiker de scanmodus van "Handmatig" naar "Automatisch" verandert, hoe weet hij dan dat het opgeslagen is?
**Oplossing**: Voeg ofwel per sectie een "Opslaan" knop toe (consistent met de Opslag sectie), of toon een bevestigings-toast wanneer een instelling automatisch wordt opgeslagen (bijv. "Thema gewijzigd" of "Scanmodus bijgewerkt"). De gebruiker moet altijd feedback krijgen dat een actie effect heeft gehad.
**Impact**: Middel

---

## Overige observaties (buiten de top 5)

- **Taalconsistentie**: Het woord "Portals" is Engels, terwijl de rest van de UI in het Nederlands is. Overweeg "Portalen" te gebruiken.
- **Mobile instellingen**: Op mobiel wordt het opslagpad afgekapt met ellipsis. De "Wijzigen" knop is niet zichtbaar in de screenshot -- controleer of deze bereikbaar is.
- **Onboarding stap 1**: De knoppen "Map selecteren" en "Nieuwe map aanmaken" leiden beide naar dezelfde `setStorageMode('browse')` actie. Ze doen dus exact hetzelfde. Ofwel de tweede knop moet een andere actie krijgen (direct een "nieuwe map" dialog), ofwel combineer ze tot een knop.
