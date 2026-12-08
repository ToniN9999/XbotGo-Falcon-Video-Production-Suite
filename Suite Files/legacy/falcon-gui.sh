#!/bin/sh
# Avvia l'interfaccia grafica su Linux. Richiede: sudo apt install python3-tk
exec python3 "$(dirname "$0")/falcon_gui.py" "$@"
