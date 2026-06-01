# SIMACAD-Edge — Planteamiento del Problema

**Sistema Integrado de Monitoreo Ambiental y Control de Acceso para Data Centers de Borde**  
Curso G8F0223 — Automatización y Control de Procesos · Universidad de Caldas

---

## 1. Contexto

Los micro data centers de borde (*edge data centers*) son recintos de infraestructura crítica ubicados cerca de los usuarios finales para reducir latencia y dependencia de conectividad centralizada. A diferencia de los grandes centros de datos corporativos, estos nodos operan en condiciones menos controladas: espacios reducidos, personal técnico limitado y menor infraestructura de seguridad física.

Tres riesgos recurrentes afectan directamente la integridad de estos recintos:

| Riesgo | Consecuencia operativa |
|--------|------------------------|
| **Acceso físico no autorizado** | Robo, sabotaje o modificación de equipos activos |
| **Acumulación de monóxido de carbono (CO)** | Fallo silencioso de UPS o generadores; riesgo para el personal |
| **Intrusión fuera de horario autorizado** | Actividad no registrada en instalaciones con equipos sin supervisión |

La norma **ASHRAE TC 9.9** establece los parámetros ambientales recomendados para salas de servidores (temperatura 18–27 °C, humedad relativa 40–60 %), pero no define mecanismos de control de acceso ni detección de gases. Los sistemas comerciales que cubren estas tres dimensiones de forma integrada tienen costos prohibitivos para instalaciones pequeñas o en países en desarrollo.

---

## 2. Problema

> **¿Cómo diseñar e implementar un sistema embebido de bajo costo que integre el control de acceso por RFID, la detección de monóxido de carbono y la detección de intrusos, garantizando que todos los eventos queden registrados con timestamp en una base de datos y sean visualizables en tiempo real desde una interfaz de supervisión?**

### Subproblemas abordados

**SP-1 — Control de acceso con trazabilidad:**  
Solo personas con credencial RFID autorizada deben poder abrir la puerta. El sistema debe distinguir entre entrada y salida para mantener un contador de ocupantes en tiempo real, ya que este contador condiciona el comportamiento del detector de intrusos.

**SP-2 — Anti-tailgating y falsos positivos en el PIR:**  
El sensor de movimiento no debe generar alarmas mientras hay personal autorizado dentro. Debe desactivarse automáticamente al registrar una entrada y reactivarse con un retardo prudencial tras la última salida, para evitar que la puerta aún abierta dispare una intrusión falsa.

**SP-3 — Ventilación de emergencia automática ante CO:**  
Niveles elevados de CO deben activar ventilación forzada de forma inmediata y sin intervención humana. La ventilación debe cesar sola cuando los niveles regresen al umbral normal, cerrando el ciclo de alarma de forma autónoma.

**SP-4 — Persistencia y observabilidad:**  
Todos los eventos (accesos, alarmas, lecturas ambientales) deben emitirse por puerto serial en un formato estructurado, ser capturados por un proceso Python, almacenados en SQLite con timestamp y consultables desde una interfaz gráfica tipo SCADA.

---

## 3. Solución implementada

SIMACAD-Edge resuelve los cuatro subproblemas mediante una arquitectura de tres capas:

```
┌─────────────────────────────────────────────────────────────────┐
│  CAPA 1 — CAMPO (Arduino UNO)                                   │
│                                                                 │
│  RC522 ──SPI──┐                    ┌── D6 ──► Servo SG90       │
│  MQ-7  ──A0───┤  simacad_fase1.cpp ├── D7 ──► Buzzer activo    │
│  PIR   ──D5───┘  (lógica de campo) └── D9 ──► Ventilador 5V    │
│                        │                                        │
│                   Serial 9600 bps                               │
└───────────────────────-│───────────────────────────────────────-┘
                         │  USB
┌────────────────────────▼───────────────────────────────────────-┐
│  CAPA 2 — BACKEND (Python)                                      │
│                                                                 │
│  serial_reader.py  ──parsea DATA/ACCESS/ALARM──►  database.py  │
│                                                        │        │
│                                                   simacad.db   │
└────────────────────────────────────────────────────────│───────-┘
                                                         │
┌────────────────────────────────────────────────────────▼───────-┐
│  CAPA 3 — SUPERVISIÓN (GUI CustomTkinter + Matplotlib)          │
│                                                                 │
│  Dashboard en vivo │ Histórico │ Estadísticas │ Configuración   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. Alcance del prototipo

### Lo que el prototipo implementa

| Componente físico | Representa en un sistema real |
|-------------------|-------------------------------|
| Servo SG90 a 30° | Cerradura electromecánica de puerta |
| Buzzer activo | Sirena de alarma local |
| Ventilador DC 5V + transistor 2N2222 | Sistema de extracción forzada de aire |
| RC522 + tarjeta RFID + llavero RFID | Lector de tarjetas de proximidad |
| MQ-7 | Sensor de CO en sala de servidores |
| PIR HC-SR501 | Detector de presencia volumétrico |
| Backend Python + SQLite | Servidor SCADA y base de datos de eventos |
| GUI CustomTkinter + Matplotlib | Panel HMI de supervisión y auditoría |

### Fuera del alcance (extensiones futuras)

- Sensores de temperatura y humedad (requeridos por ASHRAE TC 9.9 en producción)
- Comunicación inalámbrica (Wi-Fi / MQTT / LoRa)
- Múltiples zonas o puertas
- Autenticación multifactor (PIN + RFID)

---

## 5. Requisitos funcionales

### RF-01 · Control de acceso RFID

| ID | Requisito |
|----|-----------|
| RF-01.1 | El sistema reconoce dos credenciales autorizadas (tarjeta y llavero); cualquier otra UID es DESCONOCIDO. |
| RF-01.2 | Primer scan de credencial autorizada = **ENTRADA**: servo abre a 30° durante 5 s, PIR se desactiva, `personas_dentro` incrementa. |
| RF-01.3 | Segundo scan de la misma credencial = **SALIDA**: servo abre a 30° durante 5 s, `personas_dentro` decrementa. |
| RF-01.4 | Cuando `personas_dentro == 0` tras una salida, el PIR se reactiva 7 s después (anti-tailgating). |
| RF-01.5 | Credencial no reconocida = **DENEGADO**: triple bip, servo no se mueve, evento registrado en BD. |
| RF-01.6 | Tarjeta y llavero son independientes; cada una tiene su propio flag de presencia. |

### RF-02 · Detección de intrusos (PIR)

| ID | Requisito |
|----|-----------|
| RF-02.1 | El PIR solo genera alarmas cuando `personas_dentro == 0` y han pasado al menos 7 s desde la última salida. |
| RF-02.2 | Movimiento detectado con PIR armado → buzzer durante 5 s (no bloqueante) + `ALARM,INTRUSION,ALTA,INICIO` en Serial y BD. |
| RF-02.3 | Cuando el PIR vuelve a LOW → `ALARM,INTRUSION,ALTA,FIN` en Serial y BD. |

### RF-03 · Detección de gas CO (MQ-7)

| ID | Requisito |
|----|-----------|
| RF-03.1 | Si `co_adc > 400`: ventilador ON + buzzer 3 s + `ALARM,GAS,ALTA,INICIO`. |
| RF-03.2 | Cuando `co_adc ≤ 400`: ventilador OFF + `ALARM,GAS,ALTA,FIN`. |
| RF-03.3 | Buzzer de gas y de intrusión comparten el mismo pin; el OR lógico de sus timers determina si suena. |

### RF-04 · Protocolo serial y persistencia

| ID | Requisito |
|----|-----------|
| RF-04.1 | El firmware emite una línea `DATA` cada 2 s con el estado ambiental completo. |
| RF-04.2 | Todo evento de acceso genera una línea `ACCESS` con UID, credencial, acción y ocupantes actuales. |
| RF-04.3 | Toda transición de alarma (inicio y fin) genera una línea `ALARM`. |
| RF-04.4 | El script Python parsea cada prefijo y hace `INSERT` en la tabla correspondiente con timestamp Unix. |
| RF-04.5 | El proceso Python resiste líneas malformadas (las descarta) y reconexión del puerto serial. |

### RF-05 · Interfaz gráfica de supervisión

| ID | Requisito |
|----|-----------|
| RF-05.1 | Dashboard en tiempo real con valor de CO, estado PIR, personas dentro y gráfico de tendencia. |
| RF-05.2 | Historial consultable por rango de fechas para lecturas, accesos y alarmas. |
| RF-05.3 | Panel de estadísticas: KPIs del día, CO promedio por hora, accesos por día, distribución de alarmas. |
| RF-05.4 | Modo simulación que genera datos realistas sin necesidad de hardware conectado. |

---

## 6. Requisitos no funcionales

| ID | Requisito |
|----|-----------|
| RNF-01 | Loop principal del firmware completamente no bloqueante; `millis()` para todos los temporizadores. |
| RNF-02 | Comunicación serial a 9600 bps; una línea por evento; prefijo como primer campo. |
| RNF-03 | El sistema funciona en modo *standalone* sin conexión a red. |
| RNF-04 | Latencia entre scan RFID y apertura de puerta < 200 ms. |
| RNF-05 | La base de datos se crea automáticamente si no existe; no requiere configuración manual. |
| RNF-06 | La GUI refresca el dashboard cada segundo sin bloquear la lectura serial. |

---

## 7. Máquina de estados — puerta y PIR

```
                        RFID autorizado (ENTRADA)
        ┌───────────────────────────────────────────────────┐
        │                                                   ▼
  ┌─────────────┐                               ┌─────────────────────┐
  │  CERRADA    │                               │  ABIERTA 30°        │
  │  PIR activo │                               │  PIR inactivo       │
  └──────┬──────┘                               └──────────┬──────────┘
         ▲                                                  │ t = 5 s
         │                                                  ▼
         │                                      ┌─────────────────────┐
         │  dentroCount == 0                    │  CERRADA            │
         │  y t_reactivar cumplido              │  esperando PIR      │
         └──────────────────────────────────────┘  (7 s post-salida)
```

El contador `personas_dentro` garantiza que el PIR solo se rearme cuando el recinto está realmente vacío, independientemente de cuántas personas entraron y salieron.

---

## 8. Protocolo serial (contrato firmware ↔ backend)

```
DATA,<co_adc>,<pir_raw>,<pir_armado>,<personas_dentro>
ACCESS,<uid>,<credencial>,<accion>,<personas_dentro>
ALARM,<tipo>,<severidad>,<estado>
# <comentario libre — ignorado por el parser>
```

### Descripción de campos

| Mensaje | Campo | Tipo | Valores posibles |
|---------|-------|------|-----------------|
| DATA | `co_adc` | int 0–1023 | Lectura ADC del MQ-7; > 400 activa alarma |
| DATA | `pir_raw` | 0/1 | Estado físico actual del sensor |
| DATA | `pir_armado` | 0/1 | 0 = desactivado mientras hay ocupantes |
| DATA | `personas_dentro` | int ≥ 0 | Contador de credenciales activas dentro |
| ACCESS | `uid` | hex | UID de 4 bytes leído por el RC522 |
| ACCESS | `credencial` | string | `TARJETA` · `LLAVERO` · `DESCONOCIDO` |
| ACCESS | `accion` | string | `ENTRADA` · `SALIDA` · `DENEGADO` |
| ALARM | `tipo` | string | `GAS` · `INTRUSION` |
| ALARM | `severidad` | string | `ALTA` |
| ALARM | `estado` | string | `INICIO` · `FIN` |

### Ejemplos de sesión real

```
# SIMACAD v2.0 INICIO
DATA,285,0,1,0
DATA,290,0,1,0
ACCESS,A5C4D065,TARJETA,ENTRADA,1
DATA,295,0,0,1
ACCESS,A5C4D065,TARJETA,SALIDA,0
DATA,410,0,0,0
ALARM,GAS,ALTA,INICIO
DATA,430,0,0,0
DATA,380,0,0,0
ALARM,GAS,ALTA,FIN
DATA,295,1,1,0
ALARM,INTRUSION,ALTA,INICIO
DATA,295,0,1,0
ALARM,INTRUSION,ALTA,FIN
ACCESS,DEADBEEF,DESCONOCIDO,DENEGADO,0
```

---

## 9. Fases del proyecto

| # | Fase | Entregable | Estado |
|---|------|------------|--------|
| 1 | Definición del problema y requisitos | Este documento | ✅ Completo |
| 2 | Configuración del entorno de desarrollo | `platformio.ini`, `requirements.txt`, estructura de carpetas | ⬜ Pendiente  |
| 3 | Pruebas individuales de componentes | 6 sketches de diagnóstico en `firmware/01_pruebas_individuales/` | ⬜ Pendiente  |
| 4 | Firmware integrado | `firmware/02_integrado/simacad_fase1/simacad_fase1.cpp` | ⬜ Pendiente  |
| 5 | Backend Python + SQLite | `backend/serial_reader.py`, `backend/database.py` | ⬜ Pendiente |
| 6 | Interfaz gráfica SCADA | `gui/app.py` (CustomTkinter + Matplotlib) | ⬜ Pendiente |
| 7 | Prueba integrada del sistema | Sistema completo operando de forma continua | ⬜ Pendiente |
| 8 | Documentación final | Informe UCaldas formato APA 7 | ⬜ Pendiente |

---

*Documento actualizado el 2026-05-31.*
