# EasyBTW

**Automatisch je facturen ophalen en ordenen.** EasyBTW haalt facturen op uit je e-mail en webportalen (zoals je telefoonprovider of hostingpartij) en slaat ze netjes op met een gestandaardiseerde naam: `20250115 KPN.pdf`.

Geen cloud, geen abonnement — alles draait lokaal op je Mac.

---

## Wat doet het?

- **E-mail scannen** — Doorzoekt je inbox op facturen (PDF-bijlagen) via IMAP
- **Portalen scrapen** — Logt automatisch in op webportalen en downloadt facturen
- **Ordenen** — Slaat alles op als `YYYYMMDD Leverancier.pdf` in een map naar keuze
- **Veilig** — Wachtwoorden worden versleuteld opgeslagen (AES/Fernet). Optioneel met master wachtwoord

---

## Installeren

### Vereisten

- macOS 12 of nieuwer
- Internetverbinding (voor installatie)

### Stap 1: Open Terminal

Druk `Cmd + Spatie`, typ **Terminal**, druk Enter.

### Stap 2: Kopieer en plak dit

```bash
git clone https://github.com/jaccogr/EasyBTW.git ~/EasyBTW
cd ~/EasyBTW
./install.sh
```

> **Geen git?** Download dan de [ZIP](https://github.com/jaccogr/EasyBTW/archive/refs/heads/main.zip), pak uit naar `~/EasyBTW`, open Terminal en draai `~/EasyBTW/install.sh`.

Het script installeert automatisch alles wat nodig is (Python, Node.js, browser voor scraping). Dit duurt een paar minuten bij de eerste keer.

### Stap 3: Klaar

Na installatie vind je **EasyBTW** in je Applications map. Dubbelklik om te starten.

---

## Gebruik

### Eerste keer opstarten

1. Open EasyBTW (via Applications of `~/EasyBTW/start.sh`)
2. Kies of je een wachtwoord wilt instellen (of niet)
3. Stel je opslagmap in (bijv. `~/Documents/Facturen`)
4. Voeg een e-mailaccount of webportaal toe
5. Klik op scannen — je facturen verschijnen in de app

### Dagelijks gebruik

Dubbelklik de app, je facturen worden automatisch opgehaald. Je kunt ook handmatig scannen wanneer je wilt.

### Instellingen

- **Wachtwoord aan/uit** — Via Instellingen > Beveiliging
- **Opslagmap wijzigen** — Via Instellingen > Opslag
- **Thema** — Licht, donker, of volg je systeem

---

## Updaten

```bash
cd ~/EasyBTW
git pull
./install.sh
```

Je instellingen en opgeslagen facturen blijven behouden.

---

## Stoppen

Sluit het Terminal-venster, of druk `Ctrl+C`.

---

## Problemen?

| Probleem | Oplossing |
|----------|-----------|
| "EasyBTW niet gevonden" bij openen app | Draai `./install.sh` opnieuw |
| Browser opent niet | Ga handmatig naar `http://localhost:8000` |
| Poort bezet | De app kiest automatisch een vrije poort |

---

## Technisch

- **Backend**: Python / FastAPI / SQLite
- **Frontend**: React / Vite / Tailwind CSS
- **Scraping**: Playwright (Chromium)
- **Encryptie**: Fernet (AES-128-CBC) + PBKDF2 (600.000 iteraties)
- **Alles lokaal**: geen data verlaat je computer
