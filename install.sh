#!/bin/bash
# Hydra GUI Installer per Kali Linux

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}================================${NC}"
echo -e "${BLUE}  HYDRA GUI INSTALLER${NC}"
echo -e "${BLUE}================================${NC}"
echo ""

if ! grep -q "Kali" /etc/os-release 2>/dev/null; then
    echo -e "${YELLOW}Warning: Questo non sembra Kali Linux${NC}"
    echo -e "Lo script potrebbe non funzionare correttamente."
    read -p "Vuoi continuare? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

echo -e "${BLUE}[1/5]${NC} Controllo Hydra..."
if ! command -v hydra &>/dev/null; then
    echo -e "${YELLOW}Hydra non trovato. Installazione...${NC}"
    sudo apt update
    sudo apt install -y hydra
fi
echo -e "${GREEN}Hydra installato${NC}"

echo -e "${BLUE}[2/5]${NC} Controllo Python..."
if ! command -v python3 &>/dev/null; then
    echo -e "${RED}Python3 non trovato${NC}"
    sudo apt install -y python3
fi
if ! python3 -c "import tkinter" 2>/dev/null; then
    echo -e "${YELLOW}Tkinter non trovato. Installazione...${NC}"
    sudo apt install -y python3-tk
fi
echo -e "${GREEN}Python e tkinter OK${NC}"

echo -e "${BLUE}[3/5]${NC} Creazione directory..."
INSTALL_DIR="$HOME/.local/share/hydra-gui"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$INSTALL_DIR"
mkdir -p "$HOME/.local/share/applications"
mkdir -p "$HOME/Documents/HydraLogs"

echo -e "${BLUE}[4/5]${NC} Installazione GUI..."
if [ -f "$SCRIPT_DIR/hydra_gui.py" ]; then
    cp "$SCRIPT_DIR/hydra_gui.py" "$INSTALL_DIR/"
else
    echo -e "${RED}Errore: hydra_gui.py non trovato in $SCRIPT_DIR${NC}"
    exit 1
fi
chmod +x "$INSTALL_DIR/hydra_gui.py"
echo -e "${GREEN}GUI installata${NC}"

echo -e "${BLUE}[5/5]${NC} Creazione shortcut..."
cat > "$HOME/.local/share/applications/hydra-gui.desktop" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Hydra GUI
Comment=Interfaccia grafica per THC-Hydra
Exec=$INSTALL_DIR/hydra_gui.py
Icon=kali-menu
Terminal=false
Categories=Security;System;
Keywords=hydra;password;cracking;pentest;
EOF
chmod +x "$HOME/.local/share/applications/hydra-gui.desktop"

if ! grep -q "alias hydra-gui" ~/.bashrc 2>/dev/null; then
    echo "alias hydra-gui='$INSTALL_DIR/hydra_gui.py'" >> ~/.bashrc
fi

echo ""
echo -e "${GREEN}================================${NC}"
echo -e "${GREEN}  INSTALLAZIONE COMPLETATA!${NC}"
echo -e "${GREEN}================================${NC}"
echo ""
echo -e "Per avviare Hydra GUI:"
echo -e "  ${BLUE}1.${NC} Cerca 'Hydra GUI' nel menu applicazioni"
echo -e "  ${BLUE}2.${NC} Oppure digita: ${YELLOW}hydra-gui${NC}"
echo -e "  ${BLUE}3.${NC} Oppure esegui: ${YELLOW}$INSTALL_DIR/hydra_gui.py${NC}"
echo ""
