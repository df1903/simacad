#include <Arduino.h>

/* ============================================================================
 *  SIMACAD-Edge  ·  FASE 1  ·  PRUEBA INDIVIDUAL 4/6  ·  Sensor PIR HC-SR501
 * ----------------------------------------------------------------------------
 *  QUÉ HACE:
 *    Detecta MOVIMIENTO / PRESENCIA por infrarrojo pasivo. Su salida es
 *    DIGITAL: HIGH (1) cuando detecta movimiento, LOW (0) cuando no.
 *    En el proyecto sirve para: anti-intrusión, anti-tailgating (junto al RFID)
 *    y encendido de luz "lights-out".
 *
 *  AJUSTES FÍSICOS DEL MÓDULO (potenciómetros):
 *    La mayoría de PIR (HC-SR501) traen 2 potenciómetros:
 *      - SENSIBILIDAD (alcance, ~3 a 7 m).
 *      - TIEMPO (cuántos segundos mantiene la salida en HIGH tras detectar).
 *    Y un jumper de modo (repetible "H" / no repetible "L"). Para esta prueba,
 *    déjalo en modo repetible (H) si puedes.
 *
 *  NOTA: tras encenderlo, el PIR necesita ~30-60 s de estabilización inicial
 *        antes de detectar bien. Quédate quieto al principio.
 *
 *  CONEXIONES (Arduino UNO):
 *    PIR    ->  Arduino
 *    ----       -------
 *    OUT    ->  D5
 *    VCC    ->  5V
 *    GND    ->  GND
 * ============================================================================
 */

#define PIN_PIR   5

int estadoAnterior = LOW;   // Para detectar SOLO los cambios (flancos)

void setup() {
  Serial.begin(9600);
  pinMode(PIN_PIR, INPUT);
  Serial.println(F("== PRUEBA PIR (movimiento) =="));
  Serial.println(F("Estabilizando ~30 s. Quedate quieto, luego muevete..."));
  Serial.println();
}

void loop() {
  int estado = digitalRead(PIN_PIR);   // HIGH = movimiento, LOW = quieto

  // Imprimimos solo cuando hay un CAMBIO de estado, para no llenar el monitor
  if (estado != estadoAnterior) {
    if (estado == HIGH) {
      Serial.println(F(">> MOVIMIENTO detectado (PIR=1)"));
    } else {
      Serial.println(F("   sin movimiento (PIR=0)"));
    }
    estadoAnterior = estado;
  }

  delay(100);  // Muestreo rápido para captar los cambios
}
