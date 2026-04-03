#!/bin/bash
# EasyBTW Installer voor macOS
# Installeert alle vereisten en configureert de app

set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m'

INSTALL_DIR="$HOME/EasyBTW"

echo ""
echo -e "${BLUE}${BOLD}╔══════════════════════════════════════════╗${NC}"
echo -e "${BLUE}${BOLD}║         EasyBTW Installer v1.0           ║${NC}"
echo -e "${BLUE}${BOLD}║   Automatische Factuur Manager           ║${NC}"
echo -e "${BLUE}${BOLD}╚══════════════════════════════════════════╝${NC}"
echo ""

# --- 1. Check macOS ---
if [[ "$(uname)" != "Darwin" ]]; then
    echo -e "${RED}Dit script werkt alleen op macOS.${NC}"
    exit 1
fi
echo -e "${GREEN}✓${NC} macOS gedetecteerd"

# --- 2. Check/install Homebrew ---
if ! command -v brew &> /dev/null; then
    echo ""
    echo -e "${YELLOW}Homebrew is niet geinstalleerd.${NC}"
    echo "Homebrew is nodig om Python en Node.js te installeren."
    read -p "Wil je Homebrew nu installeren? (j/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Jj]$ ]]; then
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
        # Add brew to path for this session
        if [[ -f "/opt/homebrew/bin/brew" ]]; then
            eval "$(/opt/homebrew/bin/brew shellenv)"
        fi
    else
        echo -e "${RED}Homebrew is vereist. Installeer het handmatig en probeer opnieuw.${NC}"
        exit 1
    fi
fi
echo -e "${GREEN}✓${NC} Homebrew beschikbaar"

# --- 3. Install Python & Node ---
if ! command -v python3 &> /dev/null || ! python3 -c "import sys; assert sys.version_info >= (3, 11)" 2>/dev/null; then
    echo -e "${YELLOW}Python 3.11+ installeren via Homebrew...${NC}"
    brew install python@3.12
fi
echo -e "${GREEN}✓${NC} Python $(python3 --version | awk '{print $2}')"

if ! command -v node &> /dev/null; then
    echo -e "${YELLOW}Node.js installeren via Homebrew...${NC}"
    brew install node
fi
echo -e "${GREEN}✓${NC} Node.js $(node --version)"

# --- 4. Clone/download project ---
echo ""
if [ -d "$INSTALL_DIR" ]; then
    echo -e "${YELLOW}$INSTALL_DIR bestaat al.${NC}"
    read -p "Wil je het bijwerken? (j/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Jj]$ ]]; then
        if [ -d "$INSTALL_DIR/.git" ]; then
            echo "Git pull..."
            (cd "$INSTALL_DIR" && git pull)
        else
            echo -e "${YELLOW}Geen git repo gevonden, bestaande installatie wordt behouden.${NC}"
        fi
    fi
else
    # Probeer script locatie als bron
    SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
    if [ -f "$SCRIPT_DIR/start.sh" ] && [ -f "$SCRIPT_DIR/backend/requirements.txt" ]; then
        echo "Project kopiëren vanuit $SCRIPT_DIR..."
        cp -R "$SCRIPT_DIR" "$INSTALL_DIR"
    elif command -v git &> /dev/null; then
        echo -e "${YELLOW}Waar staat het EasyBTW project? (pad of git URL)${NC}"
        read -p "> " SOURCE
        if [[ "$SOURCE" == http* ]] || [[ "$SOURCE" == git@* ]]; then
            git clone "$SOURCE" "$INSTALL_DIR"
        elif [ -d "$SOURCE" ]; then
            cp -R "$SOURCE" "$INSTALL_DIR"
        else
            echo -e "${RED}Ongeldig pad of URL.${NC}"
            exit 1
        fi
    else
        echo -e "${RED}Kan het project niet vinden. Plaats install.sh in de project-root of geef een pad op.${NC}"
        exit 1
    fi
fi
echo -e "${GREEN}✓${NC} Project beschikbaar in $INSTALL_DIR"

# --- 5. Python venv + dependencies ---
echo ""
echo "Python omgeving configureren..."
if [ ! -d "$INSTALL_DIR/backend/.venv" ]; then
    python3 -m venv "$INSTALL_DIR/backend/.venv"
fi
source "$INSTALL_DIR/backend/.venv/bin/activate"
pip install -q --upgrade pip
pip install -q -r "$INSTALL_DIR/backend/requirements.txt"
echo -e "${GREEN}✓${NC} Python dependencies geinstalleerd"

# --- 6. Frontend build ---
echo ""
echo "Frontend bouwen..."
(cd "$INSTALL_DIR/frontend" && npm install --silent && npm run build)
echo -e "${GREEN}✓${NC} Frontend gebouwd"

# --- 7. Playwright browser ---
echo ""
echo "Playwright browser installeren..."
source "$INSTALL_DIR/backend/.venv/bin/activate"
python -m playwright install chromium
echo -e "${GREEN}✓${NC} Playwright Chromium geinstalleerd"

# --- 8. App bundle ---
echo ""
echo "EasyBTW.app configureren..."
# Zorg dat de .app executable is
chmod +x "$INSTALL_DIR/EasyBTW.app/Contents/MacOS/EasyBTW"
chmod +x "$INSTALL_DIR/start.sh"

# --- 9. Kopieer naar /Applications ---
echo ""
read -p "Wil je EasyBTW.app naar /Applications kopiëren? (j/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Jj]$ ]]; then
    cp -R "$INSTALL_DIR/EasyBTW.app" "/Applications/EasyBTW.app"
    echo -e "${GREEN}✓${NC} EasyBTW.app gekopieerd naar /Applications"
fi

# --- 10. Klaar ---
echo ""
echo -e "${GREEN}${BOLD}════════════════════════════════════════════${NC}"
echo -e "${GREEN}${BOLD}  Installatie geslaagd!${NC}"
echo -e "${GREEN}${BOLD}════════════════════════════════════════════${NC}"
echo ""
echo "Je kunt EasyBTW nu starten op twee manieren:"
echo ""
echo -e "  1. ${BOLD}Dubbelklik${NC} op EasyBTW in Applications (of in de projectmap)"
echo -e "  2. Via Terminal: ${BLUE}$INSTALL_DIR/start.sh${NC}"
echo ""
echo -e "De app opent in je browser op ${BLUE}http://localhost:8000${NC}"
echo ""
