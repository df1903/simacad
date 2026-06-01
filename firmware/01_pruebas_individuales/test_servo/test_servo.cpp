#include <Arduino.h>

/* ============================================================================
 *  SIMACAD-Edge  ·  FASE 1  ·  PRUEBA INDIVIDUAL 5/6  ·  Servomotor SG90
 * ----------------------------------------------------------------------------
 *  QUÉ HACE:
 *    Mueve el servo entre 0° (puerta CERRADA) y 30° (puerta ABIERTA) en bucle.
 *    El servo REPRESENTA la cerradura electromecánica de la puerta del data
 *    center (es una maqueta; en planta real sería un actuador industrial).
 *
 *  ⚠️ ALIMENTACIÓN - LA ADVERTENCIA MÁS IMPORTANTE DE TODA LA FASE 1:
 *    El SG90 da PICOS de corriente al moverse. Si lo alimentas desde el pin de
 *    5V del Arduino, esos picos pueden RESETEAR la placa (verás que el monitor
 *    se reinicia solo). SOLUCIÓN:
 *      - Alimenta el servo (cable ROJO) desde una FUENTE EXTERNA de 5V.
 *      - Une la TIERRA (GND) de esa fuente con el GND del Arduino  <-- obligatorio.
 *      - Solo el cable de SEÑAL (naranja) va al pin del Arduino.
 *    Sin tierra común, el servo no recibe bien la señal.
 *
 *  CONEXIONES (Arduino UNO):
 *    Servo SG90        ->  Destino
 *    ----------            -------
 *    Señal (naranja)   ->  D6 (~PWM)
 *    VCC   (rojo)      ->  +5V de la FUENTE EXTERNA
 *    GND   (marrón)    ->  GND común (fuente + Arduino unidos)
 *
 *  LIBRERÍA: "Servo" (ya viene incluida en el Arduino IDE).
 * ============================================================================
 */

#include <Servo.h>

#define PIN_SERVO   6

Servo puerta;

void setup() {
  Serial.begin(9600);
  puerta.attach(PIN_SERVO);
  puerta.write(0);            // Arrancamos con la puerta cerrada
  Serial.println(F("== PRUEBA SERVO SG90 (puerta) =="));
  Serial.println(F("Barriendo 0 -> 30 -> 0 grados..."));
  Serial.println();
}

void loop() {
  Serial.println(F("Puerta ABRIENDO (30 grados)"));
  puerta.write(30);
  delay(1500);

  Serial.println(F("Puerta CERRANDO (0 grados)"));
  puerta.write(0);
  delay(1500);
}
