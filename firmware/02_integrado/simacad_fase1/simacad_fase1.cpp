/* ============================================================================
 *  SIMACAD-Edge  ·  FASE 1  ·  SKETCH INTEGRADO COMPLETO
 *  Sistema Integrado de Monitoreo Ambiental y Control de Acceso — Data Center
 *  Plataforma : Arduino UNO + protoboard
 *  Versión    : 2.0  (2026-05-30)
 * ----------------------------------------------------------------------------
 *
 *  LÓGICA GENERAL
 *  ──────────────
 *  1. CONTROL DE ACCESO (RC522 → Servo)
 *     • UIDs autorizados: A5 C4 D0 65 (tarjeta) | 75 BA A9 43 (llavero)
 *     • Primer scan  = ENTRADA : servo a 30 ° durante 5 s, PIR se desactiva.
 *     • Segundo scan = SALIDA  : servo a 30 ° durante 5 s; si ya nadie queda
 *       dentro, PIR se reactiva 7 s después de la apertura (5 s puerta + 2 s).
 *     • Tarjeta y llavero se rastrean independientemente; el PIR solo se
 *       reactiva cuando NO hay nadie dentro.
 *     • RFID denegado → triple bip.
 *
 *  2. DETECCIÓN DE GAS (MQ-7 → Ventilador + Buzzer)
 *     • Si co_adc > CO_UMBRAL : buzzer 3 s, ventilador ON.
 *     • Cuando bajan los niveles  : ventilador OFF.
 *
 *  3. DETECCIÓN DE INTRUSOS (PIR → Buzzer)
 *     • PIR solo activo cuando nadie está dentro y la puerta está cerrada.
 *     • Movimiento detectado → buzzer 5 s.
 *
 *  4. BUZZER no bloqueante: gas y/o intrusión comparten el mismo pin;
 *     el buzzer suena mientras alguno de sus timers esté vigente.
 *
 * ─── PROTOCOLO SERIAL (contrato con Fase 2 — Python → DB) ──────────────────
 *
 *  DATA,<co_adc>,<pir_raw>,<pir_armado>,<personas_dentro>
 *      → lectura ambiental periódica.  Tabla: lecturas_ambientales
 *
 *  ACCESS,<uid>,<credencial>,<accion>,<personas_dentro>
 *      → accion = ENTRADA | SALIDA | DENEGADO.  Tabla: eventos_acceso
 *
 *  ALARM,<tipo>,<severidad>,<estado>
 *      → tipo     = GAS | INTRUSION
 *        severidad = ALTA
 *        estado   = INICIO | FIN.   Tabla: alarmas
 *
 *  # <mensaje libre>
 *      → comentario de diagnóstico, ignorar en la DB.
 *
 * ─── MAPA DE PINES ──────────────────────────────────────────────────────────
 *  RC522 : SS=D10, SCK=D13, MOSI=D11, MISO=D12, RST=D8, VCC=3.3 V
 *  MQ-7  : AO=A0, VCC=5 V
 *  PIR   : OUT=D5, VCC=5 V
 *  SERVO : señal=D6, VCC=5 V externo
 *  BUZZER: +=D7
 *  FAN   : base transistor=D9 (220 Ω + 2N2222 + diodo flyback)
 *  Todos los GND a riel común (incluye fuente externa del servo).
 * ============================================================================ */

#include <Arduino.h>
#include <SPI.h>
#include <MFRC522.h>
#include <Servo.h>

/* ══════════════════════════════ 1. PINES ════════════════════════════════════ */
#define PIN_RC522_SS    10
#define PIN_RC522_RST    8
#define PIN_MQ7_AO      A0
#define PIN_PIR          5
#define PIN_SERVO        6
#define PIN_BUZZER       7
#define PIN_FAN          9

/* ══════════════════════════════ 2. UMBRALES ══════════════════════════════════ */
const int CO_UMBRAL = 400;   // ADC del MQ-7; ajusta según tu sensor en reposo

/* ══════════════════════════════ 3. TIEMPOS (ms) ═════════════════════════════ */
const unsigned long PERIODO_LECTURA_MS    = 2000;
const unsigned long TIEMPO_PUERTA_MS     = 5000;   // puerta abierta 5 s
const unsigned long RETRASO_PIR_MS       = 7000;   // 5 s puerta + 2 s extra
const unsigned long BUZZER_GAS_MS        = 3000;
const unsigned long BUZZER_INTRUSION_MS  = 5000;

/* ══════════════════════════════ 4. LISTA BLANCA UIDs ════════════════════════ */
const int N_AUTORIZADOS = 2;
String listaBlanca[N_AUTORIZADOS] = { "A5 C4 D0 65", "75 BA A9 43" };
String etiquetaUID[N_AUTORIZADOS] = { "TARJETA",     "LLAVERO"     };

/* ══════════════════════════════ 5. OBJETOS ══════════════════════════════════ */
MFRC522 rfid(PIN_RC522_SS, PIN_RC522_RST);
Servo   puerta;

/* ══════════════════════════════ 6. ESTADO GLOBAL ════════════════════════════ */

// ── Presencia ──────────────────────────────────────────────────────────────
bool dentroFlags[N_AUTORIZADOS] = { false, false };
int  dentroCount = 0;   // personas autorizadas actualmente dentro

// ── Puerta / PIR ───────────────────────────────────────────────────────────
bool          puertaAbierta       = false;
unsigned long tAbrirPuerta        = 0;
bool          pirActivo           = true;
bool          esperandoReactivar  = false;
unsigned long tReactivarPIR       = 0;

// ── Buzzer (no bloqueante) ──────────────────────────────────────────────────
unsigned long tBuzzerGasFin        = 0;
unsigned long tBuzzerIntrusionFin  = 0;

// ── Alarmas ────────────────────────────────────────────────────────────────
bool gasActivo       = false;
bool intrusionActiva = false;

// ── Lecturas periódicas ────────────────────────────────────────────────────
unsigned long tUltimaLectura = 0;

/* ══════════════════════════════ 7. PROTOTIPOS ═══════════════════════════════ */
String leerUID();
int    buscarUID(const String& uid);
void   gestionarAcceso(const String& uid, int idx);
void   evaluarGas(int co);
void   evaluarPIR(int mov);
void   actualizarPuerta();
void   actualizarPIR();
void   actualizarBuzzer();
void   emitirDatos(int co, int mov);
void   bipConfirmacion();
void   bipDenegado();

/* ══════════════════════════════════════════════════════════════════════════════
 *                                  SETUP
 * ══════════════════════════════════════════════════════════════════════════════ */
void setup() {
  Serial.begin(9600);

  SPI.begin();
  rfid.PCD_Init();

  pinMode(PIN_PIR,    INPUT);
  pinMode(PIN_BUZZER, OUTPUT); digitalWrite(PIN_BUZZER, LOW);
  pinMode(PIN_FAN,    OUTPUT); digitalWrite(PIN_FAN,    LOW);

  puerta.attach(PIN_SERVO);
  puerta.write(0);   // puerta cerrada

  Serial.println(F("# SIMACAD v2.0 INICIO"));
  Serial.println(F("# DATA,co_adc,pir_raw,pir_armado,personas_dentro"));
  Serial.println(F("# ACCESS,uid,credencial,accion,personas_dentro"));
  Serial.println(F("# ALARM,tipo,severidad,estado"));
}

/* ══════════════════════════════════════════════════════════════════════════════
 *                                   LOOP
 * ══════════════════════════════════════════════════════════════════════════════ */
void loop() {

  /* ─── RFID ──────────────────────────────────────────────────────────────── */
  if (rfid.PICC_IsNewCardPresent() && rfid.PICC_ReadCardSerial()) {
    String uid = leerUID();
    int idx = buscarUID(uid);

    if (idx >= 0) {
      gestionarAcceso(uid, idx);
    } else {
      Serial.print(F("ACCESS,"));
      Serial.print(uid);
      Serial.print(F(",DESCONOCIDO,DENEGADO,"));
      Serial.println(dentroCount);
      bipDenegado();
    }

    rfid.PICC_HaltA();
    rfid.PCD_StopCrypto1();
  }

  /* ─── LECTURAS AMBIENTALES PERIÓDICAS ───────────────────────────────────── */
  if (millis() - tUltimaLectura >= PERIODO_LECTURA_MS) {
    tUltimaLectura = millis();

    int co  = analogRead(PIN_MQ7_AO);
    int mov = digitalRead(PIN_PIR);

    emitirDatos(co, mov);
    evaluarGas(co);
    evaluarPIR(mov);
  }

  /* ─── ACTUALIZACIONES NO BLOQUEANTES ────────────────────────────────────── */
  actualizarPuerta();
  actualizarPIR();
  actualizarBuzzer();
}

/* ══════════════════════════════════════════════════════════════════════════════
 *                           FUNCIONES AUXILIARES
 * ══════════════════════════════════════════════════════════════════════════════ */

/* Convierte los bytes UID a string "XX XX XX XX" en mayúsculas */
String leerUID() {
  String s = "";
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) s += "0";
    s += String(rfid.uid.uidByte[i], HEX);
    if (i < rfid.uid.size - 1) s += " ";
  }
  s.toUpperCase();
  return s;
}

/* Devuelve el índice en listaBlanca o -1 si no está */
int buscarUID(const String& uid) {
  for (int i = 0; i < N_AUTORIZADOS; i++) {
    if (listaBlanca[i] == uid) return i;
  }
  return -1;
}

/* ─── CONTROL DE ACCESO ─────────────────────────────────────────────────────
 *  Toggle entrada/salida para la credencial idx.
 *  Abre la puerta (servo 30 °, 5 s) en ambos casos.
 *  El PIR se reactiva 7 s después de abrir, SOLO si dentroCount == 0.
 * ─────────────────────────────────────────────────────────────────────────── */
void gestionarAcceso(const String& uid, int idx) {
  bool estabaDentro = dentroFlags[idx];

  if (!estabaDentro) {
    dentroFlags[idx] = true;
    dentroCount++;
    pirActivo = false;
    esperandoReactivar = false;   // cancelar posible reactivación pendiente

    Serial.print(F("ACCESS,"));
    Serial.print(uid);
    Serial.print(F(","));
    Serial.print(etiquetaUID[idx]);
    Serial.print(F(",ENTRADA,"));
    Serial.println(dentroCount);

  } else {
    dentroFlags[idx] = false;
    dentroCount--;

    Serial.print(F("ACCESS,"));
    Serial.print(uid);
    Serial.print(F(","));
    Serial.print(etiquetaUID[idx]);
    Serial.print(F(",SALIDA,"));
    Serial.println(dentroCount);

    if (dentroCount == 0) {
      esperandoReactivar = true;
      tReactivarPIR = millis() + RETRASO_PIR_MS;
    }
  }

  /* Abrir puerta */
  bipConfirmacion();
  puerta.write(30);
  puertaAbierta = true;
  tAbrirPuerta  = millis();
}

/* ─── GAS ────────────────────────────────────────────────────────────────── */
void evaluarGas(int co) {
  bool gasAhora = (co > CO_UMBRAL);

  if (gasAhora && !gasActivo) {
    gasActivo = true;
    digitalWrite(PIN_FAN, HIGH);
    tBuzzerGasFin = millis() + BUZZER_GAS_MS;
    Serial.println(F("ALARM,GAS,ALTA,INICIO"));

  } else if (!gasAhora && gasActivo) {
    gasActivo = false;
    digitalWrite(PIN_FAN, LOW);
    Serial.println(F("ALARM,GAS,ALTA,FIN"));
  }
}

/* ─── PIR / INTRUSIÓN ────────────────────────────────────────────────────── */
void evaluarPIR(int mov) {
  if (!pirActivo) return;

  bool movimientoAhora = (mov == HIGH);

  if (movimientoAhora && !intrusionActiva) {
    intrusionActiva = true;
    tBuzzerIntrusionFin = millis() + BUZZER_INTRUSION_MS;
    Serial.println(F("ALARM,INTRUSION,ALTA,INICIO"));

  } else if (!movimientoAhora && intrusionActiva) {
    intrusionActiva = false;
    Serial.println(F("ALARM,INTRUSION,ALTA,FIN"));
  }
}

/* ─── CIERRE DE PUERTA (no bloqueante) ──────────────────────────────────── */
void actualizarPuerta() {
  if (!puertaAbierta) return;

  if (millis() - tAbrirPuerta >= TIEMPO_PUERTA_MS) {
    puerta.write(0);
    puertaAbierta = false;
    Serial.println(F("# PUERTA_CERRADA"));
  }
}

/* ─── REACTIVACIÓN DEL PIR (no bloqueante) ──────────────────────────────── */
void actualizarPIR() {
  if (!esperandoReactivar) return;

  if (millis() >= tReactivarPIR) {
    esperandoReactivar = false;
    if (dentroCount == 0) {   // confirmar que nadie entró mientras esperábamos
      pirActivo       = true;
      intrusionActiva = false;   // limpiar estado de alarma anterior
      Serial.println(F("# PIR_ACTIVADO"));
    }
  }
}

/* ─── BUZZER (no bloqueante) ─────────────────────────────────────────────── */
void actualizarBuzzer() {
  unsigned long ahora = millis();
  bool gasOn        = (tBuzzerGasFin       > 0 && ahora < tBuzzerGasFin);
  bool intrusionOn  = (tBuzzerIntrusionFin > 0 && ahora < tBuzzerIntrusionFin);

  digitalWrite(PIN_BUZZER, (gasOn || intrusionOn) ? HIGH : LOW);
}

/* ─── SALIDA SERIAL DE DATOS ─────────────────────────────────────────────── */
void emitirDatos(int co, int mov) {
  Serial.print(F("DATA,"));
  Serial.print(co);
  Serial.print(F(","));
  Serial.print(mov);
  Serial.print(F(","));
  Serial.print(pirActivo ? 1 : 0);
  Serial.print(F(","));
  Serial.println(dentroCount);
}

/* ─── SONIDOS (bloqueantes cortos, < 500 ms, aceptable en prototipo) ─────── */
void bipConfirmacion() {
  digitalWrite(PIN_BUZZER, HIGH); delay(80);
  digitalWrite(PIN_BUZZER, LOW);  delay(50);
  digitalWrite(PIN_BUZZER, HIGH); delay(80);
  digitalWrite(PIN_BUZZER, LOW);
}

void bipDenegado() {
  for (int i = 0; i < 3; i++) {
    digitalWrite(PIN_BUZZER, HIGH); delay(150);
    digitalWrite(PIN_BUZZER, LOW);  delay(80);
  }
}
