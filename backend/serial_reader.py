"""
SIMACAD-Edge — lector serial.
Lee el puerto COM, parsea los tres tipos de mensajes del protocolo
(DATA / ACCESS / ALARM) y persiste en la base de datos.
Incluye modo simulación para pruebas sin hardware.

Calentamiento MQ-7: los primeros WARMUP_SECONDS segundos tras conectar,
las lecturas de CO se muestran en pantalla pero NO se guardan en la BD
porque el sensor aún no está estabilizado.
"""
import random
import threading
import time
from typing import Callable, Optional

import serial
import serial.tools.list_ports

from backend import database

WARMUP_SECONDS = 120   # 2 minutos de calentamiento del sensor MQ-7


class SerialReader:

    def __init__(self):
        self._port: Optional[serial.Serial] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._simulation = False
        self._warmup_until: float = 0.0   # epoch hasta el que dura el calentamiento

        # Callbacks (llamados desde hilo secundario)
        self.on_data:   Optional[Callable] = None   # (co_adc, pir_raw, pir_armado, personas)
        self.on_access: Optional[Callable] = None   # (uid, credencial, accion, personas)
        self.on_alarm:  Optional[Callable] = None   # (tipo, severidad, estado)
        self.on_status: Optional[Callable] = None   # (conectado: bool, mensaje: str)

    # ── API pública ───────────────────────────────────────────────────────────

    @property
    def is_warming_up(self) -> bool:
        """True mientras el sensor MQ-7 aún no se ha estabilizado."""
        return self._running and not self._simulation and time.time() < self._warmup_until

    @property
    def warmup_remaining(self) -> int:
        """Segundos restantes de calentamiento (0 si ya terminó)."""
        remaining = self._warmup_until - time.time()
        return max(0, int(remaining))

    def list_ports(self) -> list:
        return [p.device for p in serial.tools.list_ports.comports()]

    def connect(self, port: str, baud: int = 9600) -> bool:
        self.disconnect()
        try:
            # Abre el puerto con DTR/RTS desactivados para evitar el reset
            # automático del Arduino al conectar (el reset reinicia el firmware
            # y obliga al MQ-7 a recalentar desde cero)
            self._port = serial.Serial()
            self._port.port     = port
            self._port.baudrate = baud
            self._port.timeout  = 1
            self._port.dtr      = False   # evita reset por señal DTR
            self._port.rts      = False
            self._port.open()
            time.sleep(0.5)                        # espera breve de estabilización
            self._port.reset_input_buffer()        # descarta basura inicial del buffer

            self._running       = True
            self._simulation    = False
            self._warmup_until  = time.time() + WARMUP_SECONDS
            self._thread        = threading.Thread(target=self._read_loop, daemon=True)
            self._thread.start()
            self._notify_status(True, f"Conectado en {port} @ {baud} bps")
            return True
        except Exception as exc:
            self._notify_status(False, f"Error al conectar: {exc}")
            return False

    def start_simulation(self) -> None:
        self.disconnect()
        self._running       = True
        self._simulation    = True
        self._warmup_until  = 0.0   # sin calentamiento en simulación
        self._thread        = threading.Thread(target=self._simulate_loop, daemon=True)
        self._thread.start()
        self._notify_status(True, "Modo simulación activo")

    def disconnect(self) -> None:
        self._running = False
        if self._port and self._port.is_open:
            try:
                self._port.close()
            except Exception:
                pass
        self._port = None
        self._notify_status(False, "Desconectado")

    # ── Bucle de lectura real ─────────────────────────────────────────────────

    def _read_loop(self) -> None:
        while self._running:
            try:
                line = self._port.readline().decode("utf-8", errors="ignore").strip()
                if line:
                    self._parse_line(line)
            except serial.SerialException as exc:
                self._running = False
                self._notify_status(False, f"Conexión perdida: {exc}")
                break
            except Exception:
                pass

    def _parse_line(self, line: str) -> None:
        if line.startswith("#"):
            return
        parts = line.split(",")
        if not parts:
            return
        kind = parts[0].upper()

        if kind == "DATA" and len(parts) >= 5:
            try:
                co_adc   = int(parts[1])
                pir_raw  = int(parts[2])
                pir_arm  = int(parts[3])
                personas = int(parts[4])
                # Solo persiste cuando el sensor ya está calibrado
                if not self.is_warming_up:
                    database.insert_lectura(co_adc, pir_raw, pir_arm, personas)
                # El callback siempre se llama para que la UI muestre el valor en vivo
                if self.on_data:
                    self.on_data(co_adc, pir_raw, pir_arm, personas)
            except (ValueError, IndexError):
                pass

        elif kind == "ACCESS" and len(parts) >= 5:
            try:
                uid      = parts[1]
                cred     = parts[2]
                accion   = parts[3]
                personas = int(parts[4])
                database.insert_acceso(uid, cred, accion, personas)
                if self.on_access:
                    self.on_access(uid, cred, accion, personas)
            except (ValueError, IndexError):
                pass

        elif kind == "ALARM" and len(parts) >= 4:
            try:
                tipo    = parts[1]
                sev     = parts[2]
                estado  = parts[3]
                if estado == "INICIO":
                    database.insert_alarma_inicio(tipo, sev)
                elif estado == "FIN":
                    database.update_alarma_fin(tipo)
                if self.on_alarm:
                    self.on_alarm(tipo, sev, estado)
            except (ValueError, IndexError):
                pass

    # ── Simulación ────────────────────────────────────────────────────────────

    def _simulate_loop(self) -> None:
        """
        Genera datos realistas simulados para pruebas sin hardware.
        CO varía suavemente con picos ocasionales > umbral (400 ADC).
        El acceso RFID ocurre aleatoriamente.
        """
        co_base   = 210
        personas  = 0
        gas_activo      = False
        intrusion_activa = False

        uids  = ["A5 C4 D0 65", "75 BA A9 43"]
        creds = ["TARJETA",      "LLAVERO"]
        dentro = [False, False]

        while self._running:
            # ── CO ──────────────────────────────────────────────────────────
            co_base += random.randint(-15, 15)
            if random.random() < 0.03:          # pico de gas
                co_base = random.randint(380, 650)
            co_base = max(100, min(800, co_base))
            co_adc  = co_base + random.randint(-20, 20)
            co_adc  = max(0, min(1023, co_adc))

            # ── PIR ─────────────────────────────────────────────────────────
            pir_arm = 1 if personas == 0 else 0
            pir_raw = 1 if (pir_arm and random.random() < 0.04) else 0

            # ── Acceso RFID (≈ cada 30 s en promedio) ───────────────────────
            if random.random() < 0.033:
                idx   = random.randint(0, 1)
                uid   = uids[idx]
                cred  = creds[idx]
                if not dentro[idx]:
                    dentro[idx] = True
                    personas    = min(personas + 1, 10)
                    accion      = "ENTRADA"
                else:
                    dentro[idx] = False
                    personas    = max(personas - 1, 0)
                    accion      = "SALIDA"
                database.insert_acceso(uid, cred, accion, personas)
                if self.on_access:
                    self.on_access(uid, cred, accion, personas)

            # Acceso denegado ocasional
            if random.random() < 0.008:
                database.insert_acceso("FF FF FF FF", "DESCONOCIDO", "DENEGADO", personas)
                if self.on_access:
                    self.on_access("FF FF FF FF", "DESCONOCIDO", "DENEGADO", personas)
                if self.on_alarm:
                    self.on_alarm("INTRUSION", "ALTA", "INICIO")

            # ── Alarma gas ───────────────────────────────────────────────────
            gas_now = co_adc > 400
            if gas_now and not gas_activo:
                gas_activo = True
                database.insert_alarma_inicio("GAS", "ALTA")
                if self.on_alarm:
                    self.on_alarm("GAS", "ALTA", "INICIO")
            elif not gas_now and gas_activo:
                gas_activo = False
                database.update_alarma_fin("GAS")
                if self.on_alarm:
                    self.on_alarm("GAS", "ALTA", "FIN")

            # ── Alarma intrusión ────────────────────────────────────────────
            if pir_raw and not intrusion_activa:
                intrusion_activa = True
                database.insert_alarma_inicio("INTRUSION", "ALTA")
                if self.on_alarm:
                    self.on_alarm("INTRUSION", "ALTA", "INICIO")
            elif not pir_raw and intrusion_activa:
                intrusion_activa = False
                database.update_alarma_fin("INTRUSION")
                if self.on_alarm:
                    self.on_alarm("INTRUSION", "ALTA", "FIN")

            # ── Lectura periódica ────────────────────────────────────────────
            database.insert_lectura(co_adc, pir_raw, pir_arm, personas)
            if self.on_data:
                self.on_data(co_adc, pir_raw, pir_arm, personas)

            time.sleep(2)

    # ── Interno ──────────────────────────────────────────────────────────────

    def _notify_status(self, connected: bool, msg: str) -> None:
        if self.on_status:
            try:
                self.on_status(connected, msg)
            except Exception:
                pass
