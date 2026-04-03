#!/bin/bash
# EasyBTW - Launch script
# Start de backend server en open de browser

set -e

# Bepaal project root relatief aan script locatie
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"

# Kleuren
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}EasyBTW${NC} - Automatische Factuur Manager"
echo "=========================================="

# Check of venv bestaat
if [ ! -d "$PROJECT_ROOT/backend/.venv" ]; then
    echo -e "${YELLOW}Virtuele omgeving niet gevonden. Aanmaken...${NC}"
    python3 -m venv "$PROJECT_ROOT/backend/.venv"
    source "$PROJECT_ROOT/backend/.venv/bin/activate"
    pip install -q -r "$PROJECT_ROOT/backend/requirements.txt"
else
    source "$PROJECT_ROOT/backend/.venv/bin/activate"
fi

# Check of frontend gebouwd is
if [ ! -d "$PROJECT_ROOT/frontend/dist" ]; then
    echo -e "${YELLOW}Frontend niet gebouwd. Builden...${NC}"
    if command -v npm &> /dev/null; then
        (cd "$PROJECT_ROOT/frontend" && npm install && npm run build)
    else
        echo -e "${RED}npm niet gevonden. Installeer Node.js om de frontend te bouwen.${NC}"
        echo "Of start de frontend apart met: cd frontend && npm run dev"
    fi
fi

# Zoek een vrije poort, begin bij 8000
PORT=8000
while lsof -ti:$PORT >/dev/null 2>&1; do
    PORT=$((PORT + 1))
done
URL="http://localhost:$PORT"

echo ""
echo -e "Server starten op ${GREEN}$URL${NC}"
echo "Druk Ctrl+C om te stoppen"
echo ""

# Open browser na korte wachttijd (in achtergrond)
(sleep 2 && open "$URL") &

# Start uvicorn
cd "$PROJECT_ROOT/backend"
exec python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
