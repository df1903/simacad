"""
SIMACAD-Edge — capa de base de datos (SQLite).
Tres tablas: lecturas_ambientales, eventos_acceso, alarmas.
Cada registro lleva timestamp completo + columnas fecha/hora separadas
para facilitar filtros, agrupaciones y análisis futuros.
"""
import os
import sqlite3
from datetime import datetime, timedelta

from backend.config import DB_PATH


# ─── Conexión ────────────────────────────────────────────────────────────────────

def get_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ─── Inicialización del esquema ───────────────────────────────────────────────────

def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS lecturas_ambientales (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp      TEXT    NOT NULL,
                fecha          TEXT    NOT NULL,
                hora           TEXT    NOT NULL,
                dia_semana     TEXT    NOT NULL,
                co_adc         INTEGER NOT NULL,
                pir_raw        INTEGER NOT NULL,   -- 0 / 1
                pir_armado     INTEGER NOT NULL,   -- 0 / 1
                personas_dentro INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS eventos_acceso (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp       TEXT    NOT NULL,
                fecha           TEXT    NOT NULL,
                hora            TEXT    NOT NULL,
                dia_semana      TEXT    NOT NULL,
                uid_rfid        TEXT    NOT NULL,
                credencial      TEXT    NOT NULL,  -- TARJETA | LLAVERO | DESCONOCIDO
                accion          TEXT    NOT NULL,  -- ENTRADA | SALIDA | DENEGADO
                personas_dentro INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alarmas (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp_inicio TEXT    NOT NULL,
                fecha_inicio     TEXT    NOT NULL,
                hora_inicio      TEXT    NOT NULL,
                dia_semana       TEXT    NOT NULL,
                timestamp_fin    TEXT,
                fecha_fin        TEXT,
                hora_fin         TEXT,
                tipo             TEXT    NOT NULL,  -- GAS | INTRUSION
                severidad        TEXT    NOT NULL,  -- ALTA
                duracion_seg     REAL,
                reconocida       INTEGER DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_lect_fecha   ON lecturas_ambientales(fecha);
            CREATE INDEX IF NOT EXISTS idx_lect_ts      ON lecturas_ambientales(timestamp);
            CREATE INDEX IF NOT EXISTS idx_acc_fecha    ON eventos_acceso(fecha);
            CREATE INDEX IF NOT EXISTS idx_alarm_fecha  ON alarmas(fecha_inicio);
        """)
        conn.commit()
    finally:
        conn.close()


# ─── Limpieza de sesión ──────────────────────────────────────────────────────────

def close_stale_alarms() -> int:
    """
    Cierra alarmas que quedaron abiertas al terminar la sesión anterior.
    Retorna cuántas alarmas fueron cerradas.
    """
    now    = datetime.now()
    ts     = now.strftime("%Y-%m-%d %H:%M:%S")
    fecha  = now.strftime("%Y-%m-%d")
    hora   = now.strftime("%H:%M:%S")

    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, timestamp_inicio FROM alarmas WHERE timestamp_fin IS NULL"
        ).fetchall()

        for row in rows:
            try:
                inicio = datetime.strptime(row["timestamp_inicio"], "%Y-%m-%d %H:%M:%S")
                dur    = (now - inicio).total_seconds()
            except ValueError:
                dur = 0
            conn.execute(
                "UPDATE alarmas SET timestamp_fin=?, fecha_fin=?, hora_fin=?, duracion_seg=? "
                "WHERE id=?",
                (ts, fecha, hora, round(dur, 1), row["id"])
            )
        conn.commit()
        return len(rows)
    finally:
        conn.close()


# ─── Inserts ─────────────────────────────────────────────────────────────────────

def _now_parts():
    now = datetime.now()
    return (
        now.strftime("%Y-%m-%d %H:%M:%S"),
        now.strftime("%Y-%m-%d"),
        now.strftime("%H:%M:%S"),
        now.strftime("%A"),   # día de semana en inglés; se puede cambiar a locale
    )


def insert_lectura(co_adc: int, pir_raw: int, pir_armado: int, personas_dentro: int) -> None:
    ts, fecha, hora, dia = _now_parts()
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO lecturas_ambientales "
            "(timestamp, fecha, hora, dia_semana, co_adc, pir_raw, pir_armado, personas_dentro) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ts, fecha, hora, dia, co_adc, pir_raw, pir_armado, personas_dentro)
        )
        conn.commit()
    finally:
        conn.close()


def insert_acceso(uid_rfid: str, credencial: str, accion: str, personas_dentro: int) -> None:
    ts, fecha, hora, dia = _now_parts()
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO eventos_acceso "
            "(timestamp, fecha, hora, dia_semana, uid_rfid, credencial, accion, personas_dentro) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ts, fecha, hora, dia, uid_rfid, credencial, accion, personas_dentro)
        )
        conn.commit()
    finally:
        conn.close()


def insert_alarma_inicio(tipo: str, severidad: str) -> None:
    ts, fecha, hora, dia = _now_parts()
    conn = get_connection()
    try:
        # Cierra alarma abierta del mismo tipo si existiera
        conn.execute(
            "UPDATE alarmas SET timestamp_fin=?, fecha_fin=?, hora_fin=? "
            "WHERE tipo=? AND timestamp_fin IS NULL",
            (ts, fecha, hora, tipo)
        )
        conn.execute(
            "INSERT INTO alarmas "
            "(timestamp_inicio, fecha_inicio, hora_inicio, dia_semana, tipo, severidad) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (ts, fecha, hora, dia, tipo, severidad)
        )
        conn.commit()
    finally:
        conn.close()


def update_alarma_fin(tipo: str) -> None:
    now = datetime.now()
    ts_fin = now.strftime("%Y-%m-%d %H:%M:%S")
    fecha_fin = now.strftime("%Y-%m-%d")
    hora_fin  = now.strftime("%H:%M:%S")

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, timestamp_inicio FROM alarmas "
            "WHERE tipo=? AND timestamp_fin IS NULL "
            "ORDER BY timestamp_inicio DESC LIMIT 1",
            (tipo,)
        ).fetchone()
        if row:
            inicio = datetime.strptime(row["timestamp_inicio"], "%Y-%m-%d %H:%M:%S")
            dur = (now - inicio).total_seconds()
            conn.execute(
                "UPDATE alarmas SET timestamp_fin=?, fecha_fin=?, hora_fin=?, duracion_seg=? "
                "WHERE id=?",
                (ts_fin, fecha_fin, hora_fin, round(dur, 1), row["id"])
            )
            conn.commit()
    finally:
        conn.close()


def acknowledge_alarm(alarm_id: int) -> None:
    conn = get_connection()
    try:
        conn.execute("UPDATE alarmas SET reconocida=1 WHERE id=?", (alarm_id,))
        conn.commit()
    finally:
        conn.close()


# ─── Queries ─────────────────────────────────────────────────────────────────────

def get_lecturas_recientes(n: int = 60) -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM lecturas_ambientales ORDER BY id DESC LIMIT ?", (n,)
        ).fetchall()
        return [dict(r) for r in rows][::-1]
    finally:
        conn.close()


def get_lecturas_rango(fecha_inicio: str, fecha_fin: str) -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM lecturas_ambientales "
            "WHERE fecha BETWEEN ? AND ? ORDER BY timestamp DESC LIMIT 5000",
            (fecha_inicio, fecha_fin)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_eventos_acceso_rango(fecha_inicio: str, fecha_fin: str) -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM eventos_acceso "
            "WHERE fecha BETWEEN ? AND ? ORDER BY timestamp DESC LIMIT 2000",
            (fecha_inicio, fecha_fin)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_alarmas_rango(fecha_inicio: str, fecha_fin: str) -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM alarmas "
            "WHERE fecha_inicio BETWEEN ? AND ? ORDER BY timestamp_inicio DESC LIMIT 1000",
            (fecha_inicio, fecha_fin)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_alarmas_activas() -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM alarmas WHERE timestamp_fin IS NULL ORDER BY timestamp_inicio"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ─── Estadísticas ────────────────────────────────────────────────────────────────

def get_estadisticas() -> dict:
    hoy = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        s = {}

        s["total_lecturas"] = conn.execute(
            "SELECT COUNT(*) FROM lecturas_ambientales"
        ).fetchone()[0]

        row = conn.execute(
            "SELECT AVG(co_adc), MAX(co_adc), MIN(co_adc) "
            "FROM lecturas_ambientales WHERE fecha=?", (hoy,)
        ).fetchone()
        s["co_avg_hoy"] = round(row[0] or 0, 1)
        s["co_max_hoy"] = row[1] or 0
        s["co_min_hoy"] = row[2] or 0

        s["accesos_hoy"] = conn.execute(
            "SELECT COUNT(*) FROM eventos_acceso WHERE fecha=? AND accion='ENTRADA'", (hoy,)
        ).fetchone()[0]

        s["denegados_hoy"] = conn.execute(
            "SELECT COUNT(*) FROM eventos_acceso WHERE fecha=? AND accion='DENEGADO'", (hoy,)
        ).fetchone()[0]

        s["alarmas_hoy"]           = conn.execute(
            "SELECT COUNT(*) FROM alarmas WHERE fecha_inicio=?", (hoy,)
        ).fetchone()[0]
        s["alarmas_gas_hoy"]       = conn.execute(
            "SELECT COUNT(*) FROM alarmas WHERE fecha_inicio=? AND tipo='GAS'", (hoy,)
        ).fetchone()[0]
        s["alarmas_intrusion_hoy"] = conn.execute(
            "SELECT COUNT(*) FROM alarmas WHERE fecha_inicio=? AND tipo='INTRUSION'", (hoy,)
        ).fetchone()[0]

        return s
    finally:
        conn.close()


def get_co_por_hora_hoy() -> list:
    hoy = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT substr(hora,1,2) AS hora_num, "
            "AVG(co_adc) AS avg_co, MAX(co_adc) AS max_co "
            "FROM lecturas_ambientales WHERE fecha=? "
            "GROUP BY hora_num ORDER BY hora_num",
            (hoy,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_accesos_por_dia(n_dias: int = 7) -> list:
    desde = (datetime.now() - timedelta(days=n_dias)).strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT fecha, "
            "COUNT(*) AS total, "
            "SUM(CASE WHEN accion='DENEGADO' THEN 1 ELSE 0 END) AS denegados "
            "FROM eventos_acceso WHERE fecha >= ? "
            "GROUP BY fecha ORDER BY fecha",
            (desde,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_co_serie_hoy() -> list:
    """Retorna todos los valores CO del día para histograma."""
    hoy = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT co_adc FROM lecturas_ambientales WHERE fecha=? ORDER BY timestamp",
            (hoy,)
        ).fetchall()
        return [r[0] for r in rows]
    finally:
        conn.close()
