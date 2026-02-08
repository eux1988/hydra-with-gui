#!/bin/bash
# Uninstaller per Hydra GUI

INSTALL_DIR="$HOME/.local/share/hydra-gui"

echo "Rimozione Hydra GUI..."

rm -rf "$INSTALL_DIR"
rm -f "$HOME/.local/share/applications/hydra-gui.desktop"
if [ -f ~/.bashrc ]; then
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' '/alias hydra-gui/d' ~/.bashrc 2>/dev/null || true
    else
        sed -i '/alias hydra-gui/d' ~/.bashrc 2>/dev/null || true
    fi
fi

echo "Hydra GUI rimosso."
echo "Nota: I log in ~/Documents/HydraLogs/ non sono stati eliminati."
