"""SIMACAD-Edge — configuración global"""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH  = os.path.join(BASE_DIR, "database", "simacad.db")

DEFAULT_PORT  = "COM12"
DEFAULT_BAUD  = 9600
CO_UMBRAL     = 400
CHART_POINTS  = 60   # últimas N lecturas en el gráfico en vivo
