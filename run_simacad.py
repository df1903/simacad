"""
SIMACAD-Edge — punto de entrada.
Uso:
    python run_simacad.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend import database
from gui.app import SimacadApp

if __name__ == "__main__":
    database.init_db()
    cerradas = database.close_stale_alarms()
    if cerradas:
        print(f"[inicio] {cerradas} alarma(s) sin cerrar de la sesión anterior fueron cerradas.")
    app = SimacadApp()
    app.mainloop()
