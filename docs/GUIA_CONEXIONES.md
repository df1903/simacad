# Guía de Conexiones — FASE 1 (Hardware sobre protoboard)
## Proyecto SIMACAD-Edge · Arduino UNO

> Tenla abierta mientras armas. La regla de oro del cableado: **primero la energía y las tierras, después las señales.** Y siempre **desconecta el USB del Arduino mientras conectas o mueves cables**.

---

## 1. Idea general del montaje

El Arduino UNO es el cerebro. La protoboard sirve para **repartir energía** y **dar puntos de conexión** a los sensores. Vas a crear sobre la protoboard **tres "buses" (rieles)**:

1. **Riel de 5 V** → alimenta el MQ-7 y el PIR.
2. **Punto de 3.3 V** → alimenta **solo** el RC522 (el RFID).
3. **Riel de tierra común (GND)** → aquí se unen TODAS las tierras: la del Arduino, la de todos los sensores y la de la fuente externa del servo y ventilador.

La mayoría de protoboards tienen dos pares de líneas largas en los bordes (marcadas `+` y `–`). Usa una línea larga como **riel de 5 V** y otra como **riel de GND**. El 3.3 V del RC522 lo llevas con un cable directo del pin 3.3V del Arduino al RC522 (es un solo consumidor, no necesita riel propio).

---

## 2. Tabla maestra de conexiones (cable por cable)

| Componente | Pin del componente | Va a… | Tipo |
|---|---|---|---|
| **RC522 (RFID)** | SDA / SS | Arduino **D10** | SPI – Slave Select |
| RC522 | SCK | Arduino **D13** | SPI – reloj |
| RC522 | MOSI | Arduino **D11** | SPI – datos salida |
| RC522 | MISO | Arduino **D12** | SPI – datos entrada |
| RC522 | RST | Arduino **D8** | ⚠️ **D8**, no D9 — D9 es el ventilador |
| RC522 | **VCC** | **3.3 V** del Arduino | ⚠️ **NUNCA a 5 V** |
| RC522 | GND | Riel **GND común** | — |
| **MQ-7 (CO)** | AO | Arduino **A0** | Analógica |
| MQ-7 | VCC | Riel **5 V** | Consume bastante (calefactor); precalentar 60 s |
| MQ-7 | GND | Riel **GND común** | — |
| **PIR HC-SR501** | OUT | Arduino **D5** | Digital 0/1 |
| PIR | VCC | Riel **5 V** | — |
| PIR | GND | Riel **GND común** | — |
| **Servo SG90** | Señal (naranja) | Arduino **D6 (~PWM)** | PWM |
| Servo | VCC (rojo) | **+5 V de la FUENTE EXTERNA** | ⚠️ no del Arduino |
| Servo | GND (marrón) | Riel **GND común** | ⚠️ unir con GND Arduino |
| **Buzzer activo** | + / S | Arduino **D7** | Digital |
| Buzzer | – / GND | Riel **GND común** | — |
| **Ventilador 5V** | Hilo (+) rojo | **+5 V de la FUENTE EXTERNA** | misma fuente del servo |
| Ventilador | Hilo (–) negro | Colector del transistor 2N2222 | via transistor |
| **Transistor 2N2222** | Base (B) | Arduino **D9** → **220 Ω** | control ON/OFF |
| Transistor | Colector (C) | Hilo (–) ventilador + Ánodo 1N4007 | — |
| Transistor | Emisor (E) | Riel **GND común** | — |
| **Diodo 1N4007** | Cátodo (banda) | Hilo (+) ventilador (= fuente 5V) | flyback antiparásito |
| Diodo | Ánodo | Colector transistor | — |

**Pines libres:** D0, D1 (Serial hacia PC — Fase 2), D2, D3, D4, A1–A5.

---

## 3. Orden recomendado de montaje (paso a paso)

Hazlo en este orden y enchufa el USB **solo al final** de cada bloque para probar.

**Paso 1 — Energía y tierras (con el USB desconectado).**
1. Cable del pin **5V** del Arduino al **riel + (5 V)** de la protoboard.
2. Cable del pin **GND** del Arduino al **riel – (GND)** de la protoboard.
3. (Aún no conectes la fuente externa del servo; eso es el Paso 5.)

**Paso 2 — RC522 (RFID), el más delicado.**
1. **VCC del RC522 → pin 3.3V del Arduino** (cable directo, NO al riel de 5 V).
2. GND del RC522 → riel GND.
3. SS→D10, SCK→D13, MOSI→D11, MISO→D12, **RST→D8**.
4. Revisa dos veces el VCC antes de enchufar el USB. *5 V daña el módulo.*

**Paso 3 — Sensores de 5 V (MQ-7, PIR).**
1. VCC de cada uno → riel **5 V**.
2. GND de cada uno → riel **GND**.
3. Señales: MQ-7(AO)→A0, PIR(OUT)→D5.

**Paso 4 — Buzzer.**
1. `+` → D7, `–` → riel GND.

**Paso 5 — Servo con fuente externa (lo último).**
1. **Rojo del servo → +5 V de la fuente externa** (4 pilas AA, un *power bank* con módulo, o una fuente de 5 V).
2. **Marrón del servo → riel GND** y **une el GND de la fuente externa con el GND del Arduino** en ese mismo riel. *Sin tierra común el servo no funciona.*
3. **Naranja del servo → D6.**

**Paso 6 — Conecta el USB del Arduino al PC** y abre el Monitor Serial a **9600 baudios**.

---

## 4. Advertencias eléctricas que NO te puedes saltar

1. **RC522 a 3.3 V, jamás a 5 V.** Es el error que más módulos quema. Las señales SPI del UNO son de 5 V; en maqueta suele tolerarlo, pero si el lector se comporta raro considera divisores resistivos en MOSI/SS/SCK/RST.
2. **El servo SIEMPRE con fuente externa y tierra común.** Los picos de corriente al moverse **reinician el Arduino** si se alimenta del pin 5V de la placa. Fuente aparte + GND unido lo resuelve.
3. **El ventilador NUNCA directo al pin del Arduino.** El motor consume ~200 mA; el pin aguanta 40 mA. Usa siempre el transistor 2N2222 + diodo flyback 1N4007. Comparte la fuente externa de 5 V del servo.
4. **El MQ-7 necesita precalentar mínimo 60 s.** No fijes el umbral de CO hasta que la lectura en reposo se estabilice.

---

## 5. Tabla rápida de fallas comunes (troubleshooting)

| Síntoma | Causa probable | Solución |
|---|---|---|
| El Arduino se reinicia al mover el servo | Servo alimentado del propio Arduino | Fuente externa + tierra común |
| El RFID nunca lee / lee basura | VCC a 5 V, o un cable SPI mal | Revisa 3.3 V y SS/SCK/MOSI/MISO/**RST(D8)** |
| El MQ-7 da un valor altísimo y fijo | No ha precalentado | Espera 1–5 min y vuelve a mirar |
| El buzzer no suena con HIGH | Es un buzzer **pasivo** | Usa `tone()` (ver `test_buzzer.cpp`) |
| El PIR dispara siempre al inicio | Aún se está estabilizando | Espera 30–60 s tras encender |
| El ventilador no arranca | Sin transistor, tierra no común o fuente no conectada | Verifica 2N2222 + diodo + fuente externa + GND unido |
| El transistor 2N2222 se calienta mucho | Ventilador consume demasiado para ese transistor | Usa TIP31C o MOSFET 2N7000 para mayor corriente |

---

## 6. Protocolo serial (contrato con el backend Python)

El sketch integrado imprime **siempre el mismo formato** por Serial:

```
DATA,<co_adc>,<pir_raw>,<pir_armado>,<personas_dentro>
ACCESS,<uid>,<credencial>,<accion>,<personas_dentro>
ALARM,<tipo>,<severidad>,<estado>     (estado = INICIO | FIN)
# <comentario libre — ignorado por el parser>
```

El script Python (`backend/serial_reader.py`) lee ese puerto Serial, separa cada línea por comas y la guarda en su tabla correspondiente:

- `DATA…` → tabla **lecturas_ambientales**
- `ACCESS…` → tabla **eventos_acceso**
- `ALARM…` → tabla **alarmas** (el `INICIO`/`FIN` llena `timestamp_inicio` y `timestamp_fin`)

Respetar este formato exactamente evita tener que modificar el parser cada vez que cambia el firmware.

---

## 7. Checklist de cierre del montaje

- [ ] Los 3 sensores (RC522, MQ-7, PIR) entregan lecturas coherentes por el Monitor Serial.
- [ ] El servo abre (30°) y cierra (0°); el buzzer suena.
- [ ] El ventilador enciende y apaga vía transistor sin calentar el Arduino.
- [ ] El RFID distingue credencial autorizada vs. denegada (con los UIDs reales en la lista blanca).
- [ ] Las líneas `DATA / ACCESS / ALARM` salen bien formadas y estables.
- [ ] El Arduino **no se reinicia** al mover el servo ni al encender el ventilador.
- [ ] Anotaste los UIDs reales de tarjeta y llavero, y calibraste el umbral de CO.
