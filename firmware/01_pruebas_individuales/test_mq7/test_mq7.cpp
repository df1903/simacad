#include <Arduino.h>

/* ============================================================================
 *  SIMACAD-Edge  ·  FASE 1  ·  PRUEBA INDIVIDUAL 3/6  ·  Sensor MQ-7 (CO)
 * ----------------------------------------------------------------------------
 *  QUÉ HACE:
 *    Lee el valor ANALÓGICO del MQ-7 (sensor de monóxido de carbono, gas que
 *    libera una combustión incipiente) y lo imprime como número 0..1023.
 *    A mayor concentración de CO -> mayor valor ADC.
 *
 *  ⚠️ PRECALENTAMIENTO (NO TE SALTES ESTO):
 *    El MQ-7 tiene un calefactor interno. Necesita varios MINUTOS encendido
 *    para estabilizarse. En frío da lecturas falsas. Por eso este sketch
 *    espera y muestra el tiempo transcurrido. NO calibres el umbral de CO
 *    hasta que el valor en reposo se estabilice.
 *    ⚠️ VERIFICAR la curva Rs/Ro del datasheet del MQ-7 para convertir a ppm.
 *    En la maqueta basta con detectar un AUMENTO claro del valor ADC.
 *
 *  CÓMO PROBARLO SIN PELIGRO:
 *    Acerca (con cuidado) una fuente pequeña de humo controlado: el valor debe
 *    SUBIR notablemente y luego volver a bajar al ventilar. No uses llamas
 *    cerca de la protoboard.
 *
 *  CONEXIONES (Arduino UNO):
 *    MQ-7   ->  Arduino
 *    ----       -------
 *    AO     ->  A0      (salida analógica = lectura principal)
 *    DO     ->  D4      (salida digital por umbral, OPCIONAL)
 *    VCC    ->  5V      (consume bastante por el calefactor)
 *    GND    ->  GND
 * ============================================================================
 */

#define PIN_MQ7_AO   A0    // Salida analógica del sensor
#define PIN_MQ7_DO    4    // Salida digital opcional (HIGH/LOW por umbral interno)

const unsigned long PRECALENTAMIENTO_MS = 60000UL;  // 60 s de demostración.
// ⚠️ Para medidas serias el fabricante recomienda varios minutos. Aquí usamos
//    60 s solo para no eternizar la prueba de Fase 1.

void setup() {
  Serial.begin(9600);
  pinMode(PIN_MQ7_DO, INPUT);   // El pin digital es opcional
  Serial.println(F("== PRUEBA MQ-7 (CO) =="));
  Serial.println(F("Precalentando el sensor... espera a que el valor se estabilice."));
  Serial.println();
}

void loop() {
  int valorADC = analogRead(PIN_MQ7_AO);   // 0..1023
  int digitalDO = digitalRead(PIN_MQ7_DO); // 0 o 1 (depende del potenciómetro del módulo)

  unsigned long t = millis();

  Serial.print(F("t="));
  Serial.print(t / 1000);
  Serial.print(F("s | CO (ADC A0)= "));
  Serial.print(valorADC);
  Serial.print(F(" | DO(D4)= "));
  Serial.print(digitalDO);

  if (t < PRECALENTAMIENTO_MS) {
    Serial.println(F("  [PRECALENTANDO - no calibrar todavia]"));
  } else {
    Serial.println(F("  [LISTO - este valor en reposo sirve de referencia]"));
  }

  delay(1000);  // Lectura cada segundo
}
