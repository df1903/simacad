#include <Arduino.h>

/* ============================================================================
 *  SIMACAD-Edge  ·  FASE 1  ·  PRUEBA INDIVIDUAL 2/6  ·  Lector RFID RC522
 * ----------------------------------------------------------------------------
 *  QUÉ HACE:
 *    Lee el UID (número de serie único) de cualquier tarjeta o llavero RFID
 *    que acerques al lector y lo imprime por el Monitor Serial.
 *
 *  POR QUÉ ES LA PRIMERA PRUEBA:
 *    Necesitas conocer el UID REAL de tu tag para meterlo en la "lista blanca"
 *    del sketch integrado (control de acceso). Sin este dato, el RFID nunca
 *    autorizará a nadie. Anota el UID que aparezca aquí.
 *
 *  CONEXIONES (Arduino UNO):
 *    RC522  ->  Arduino
 *    -----      -------
 *    SDA/SS ->  D10
 *    SCK    ->  D13
 *    MOSI   ->  D11
 *    MISO   ->  D12
 *    RST    ->  D8
 *    VCC    ->  3.3V   <-- ¡IMPORTANTE! NUNCA a 5V, lo daña.
 *    GND    ->  GND
 *
 *  LIBRERÍA NECESARIA (Gestor de Librerías de Arduino IDE):
 *    "MFRC522" de GithubCommunity / Miguel Balboa.
 *    "SPI" ya viene incluida con el IDE.
 * ============================================================================
 */

#include <SPI.h>       // Bus de comunicación serie síncrona usado por el RC522
#include <MFRC522.h>   // Librería de alto nivel para el lector RFID

// --- Asignación de pines (ver mapa de pines §1.2 del plan de fases) ---
#define PIN_SS   10    // Slave Select (SDA del módulo)
#define PIN_RST   8    // Reset del módulo

// Creamos el objeto que representa al lector, indicándole sus dos pines de control
MFRC522 rfid(PIN_SS, PIN_RST);

void setup() {
  Serial.begin(9600);          // Abrimos el puerto serie a 9600 baudios
  while (!Serial) { ; }        // (En UNO no bloquea; útil si migras a otra placa)

  SPI.begin();                 // Inicia el bus SPI
  rfid.PCD_Init();             // Inicia el lector RFID (PCD = Proximity Coupling Device)

  Serial.println(F("== PRUEBA RC522 =="));
  Serial.println(F("Acerca una tarjeta o llavero al lector..."));
  Serial.println();
}

void loop() {
  // 1) ¿Hay una tarjeta nueva en el campo del lector?
  if (!rfid.PICC_IsNewCardPresent()) return;   // Si no hay, salimos y reintentamos

  // 2) ¿Pudimos leer su número de serie?
  if (!rfid.PICC_ReadCardSerial()) return;     // Si la lectura falla, reintentamos

  // 3) Construimos el UID como texto hexadecimal separado por espacios
  String uid = "";
  for (byte i = 0; i < rfid.uid.size; i++) {
    if (rfid.uid.uidByte[i] < 0x10) uid += "0";        // Cero a la izquierda si hace falta
    uid += String(rfid.uid.uidByte[i], HEX);            // Byte en hexadecimal
    if (i < rfid.uid.size - 1) uid += " ";              // Separador entre bytes
  }
  uid.toUpperCase();   // Lo dejamos en MAYÚSCULAS para que coincida con la lista blanca

  // 4) Lo mostramos. ¡COPIA ESTE VALOR para la lista blanca del sketch integrado!
  Serial.print(F(">> UID leido: "));
  Serial.println(uid);

  // 5) Detenemos la comunicación con la tarjeta para poder leer la siguiente
  rfid.PICC_HaltA();

  delay(500);  // Pequeña pausa para no repetir la misma lectura muchas veces
}
