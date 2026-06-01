#include <Arduino.h>

/* ============================================================================
 *  SIMACAD-Edge  ·  FASE 1  ·  PRUEBA INDIVIDUAL 1/6  ·  Buzzer (alarma)
 * ----------------------------------------------------------------------------
 *  QUÉ HACE:
 *    Hace sonar el buzzer con distintos patrones. El buzzer REPRESENTA la
 *    sirena del sistema de alarma del data center (incendio, intrusión, etc.).
 *
 *  ¿BUZZER ACTIVO O PASIVO?  (afecta cómo se programa)
 *    - ACTIVO: ya trae su oscilador. Suena solo con poner el pin en HIGH.
 *              (Es el recomendado por el plan y el que asume este código.)
 *    - PASIVO: necesita una señal de frecuencia. Se usa tone()/noTone().
 *    Este sketch prueba PRIMERO como activo (HIGH/LOW) y LUEGO demuestra tone()
 *    por si el tuyo fuera pasivo. Usa el método con el que SÍ suene.
 *
 *  CONEXIONES (Arduino UNO):
 *    Buzzer ->  Arduino
 *    ------     -------
 *    + (S)  ->  D7
 *    - (GND)->  GND
 * ============================================================================
 */

#define PIN_BUZZER   7

void setup() {
  Serial.begin(9600);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);
  Serial.println(F("== PRUEBA BUZZER =="));
}

void loop() {
  // ---- Método 1: buzzer ACTIVO (HIGH/LOW) ----
  Serial.println(F("[Activo] Bip corto (confirmacion de acceso)"));
  digitalWrite(PIN_BUZZER, HIGH); delay(120); digitalWrite(PIN_BUZZER, LOW);
  delay(700);

  Serial.println(F("[Activo] Bip doble (acceso denegado)"));
  for (int i = 0; i < 2; i++) {
    digitalWrite(PIN_BUZZER, HIGH); delay(120);
    digitalWrite(PIN_BUZZER, LOW);  delay(120);
  }
  delay(700);

  Serial.println(F("[Activo] Continuo 1 s (alarma critica)"));
  digitalWrite(PIN_BUZZER, HIGH); delay(1000); digitalWrite(PIN_BUZZER, LOW);
  delay(1000);

  // ---- Método 2: por si tu buzzer fuera PASIVO ----
  Serial.println(F("[Pasivo] Tono 1000 Hz (usa esto solo si lo de arriba no sono)"));
  tone(PIN_BUZZER, 1000, 400);   // 1000 Hz durante 400 ms
  delay(1500);

  Serial.println(F("----- repite -----"));
}

