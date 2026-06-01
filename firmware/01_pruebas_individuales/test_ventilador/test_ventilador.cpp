#include <Arduino.h>

/* ============================================================================
 *  SIMACAD-Edge  ·  FASE 1  ·  PRUEBA INDIVIDUAL 6/6  ·  Ventilador 5V
 * ----------------------------------------------------------------------------
 *  QUÉ HACE:
 *    Enciende y apaga un ventilador DC de 5V utilizando un transistor 2N2222.
 *    El ventilador REPRESENTA el sistema de ventilación/refrigeración del
 *    centro de datos.
 *
 *  ¿POR QUÉ NO CONECTAR EL VENTILADOR DIRECTO AL ARDUINO?
 *    Los pines del Arduino pueden suministrar muy poca corriente. Un ventilador
 *    consume más corriente de la que un pin puede entregar de forma segura.
 *    Por eso usamos un transistor como interruptor electrónico.
 *
 *  COMPONENTES:
 *    - Arduino UNO
 *    - Ventilador DC 5V
 *    - Transistor 2N2222
 *    - Resistencia 220Ω
 *    - Diodo 1N4007
 *
 *  CONEXIONES (Arduino UNO):
 *
 *    Arduino D9       -> Resistencia 220Ω -> Base (B) del 2N2222
 *    Emisor (E)       -> GND Arduino
 *    Colector (C)     -> Negativo del ventilador
 *    Positivo ventilador -> +5V
 *
 *    Diodo 1N4007:
 *      Cátodo (lado de la raya) -> +5V
 *      Ánodo                    -> Colector
 *
 *  NOTA:
 *    Si utilizas una fuente externa para alimentar el ventilador,
 *    debes unir el GND de la fuente con el GND del Arduino.
 * ============================================================================ */

#include <Arduino.h>

#define PIN_FAN 9

unsigned long ultimoCambio = 0;
const unsigned long INTERVALO = 10000; // 10 segundos
bool fanEncendido = false;

void setup() {
  Serial.begin(9600);
  pinMode(PIN_FAN, OUTPUT);
  digitalWrite(PIN_FAN, LOW);
  Serial.println(F("== PRUEBA VENTILADOR 5V =="));
  Serial.println(F("Ventilador APAGADO"));
}

void loop() {
  unsigned long ahora = millis();

  if (ahora - ultimoCambio >= INTERVALO) {
    ultimoCambio = ahora;
    fanEncendido = !fanEncendido;

    if (fanEncendido) {
      digitalWrite(PIN_FAN, HIGH);
      Serial.println(F("Ventilador ENCENDIDO"));
    } else {
      digitalWrite(PIN_FAN, LOW);
      Serial.println(F("Ventilador APAGADO"));
    }
  }
}