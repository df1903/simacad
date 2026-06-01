# SIMACAD-Edge

**Sistema Integrado de Monitoreo Ambiental y Control de Acceso para Data Centers de Borde**

> Proyecto académico — G8F0223 Automatización y Control de Procesos  
> Universidad de Caldas · Facultad de Ingenierías

---

## Descripción general

SIMACAD-Edge es un prototipo embebido que implementa tres capas de seguridad y monitoreo para un recinto tipo micro data center:

- **Control de acceso** mediante tarjetas RFID con registro de ocupantes
- **Detección de gas CO** con ventilación automática de emergencia
- **Detección de intrusos (PIR)** con lógica anti-tailgating
- **Registro persistente** en base de datos SQLite con timestamps completos
- **Interfaz SCADA** tipo dashboard con datos en tiempo real, histórico y estadísticas

El sistema opera sobre un **Arduino UNO** como nodo de campo y una **aplicación Python** como capa de supervisión, conectados por puerto serial.

---

## Contexto del problema

Los micro data centers de borde (edge data centers) enfrentan tres riesgos críticos que los sistemas de gestión convencional no cubren de forma integrada:

1. **Acceso no autorizado** al recinto físico
2. **Acumulación de monóxido de carbono (CO)** por falla de UPS o generadores
3. **Intrusión** cuando el recinto debe permanecer vacío

SIMACAD-Edge integra los tres controles en un único nodo embebido de bajo costo, alineado con las recomendaciones ambientales de la norma **ASHRAE TC 9.9**.

---

## Arquitectura del sistema

```
┌──────────────────────────────────────────────────────────────────┐
│                        CAPAS DEL SISTEMA                        │
├──────────────┬───────────────────────────┬──────────────────────┤
│   HARDWARE   │        FIRMWARE           │  SOFTWARE (PC)       │
│              │                           │                      │
│  RC522 RFID  │  simacad_fase1.cpp        │  serial_reader.py    │
│  MQ-7 (CO)   │  ├─ Máquina de estados   │  database.py         │
│  PIR HC-SR501│  ├─ Protocolo serial      │  gui/app.py          │
│  Servo SG90  │  └─ Lógica no bloqueante  │  run_simacad.py      │
│  Buzzer      │                           │                      │
│  Ventilador  │       9600 bps            │  SQLite (simacad.db) │
│              │  <─── COM serial ─────>   │                      │
└──────────────┴───────────────────────────┴──────────────────────┘
```

**Flujo de datos:**

```
Arduino → Serial (DATA/ACCESS/ALARM) → SerialReader → SQLite → GUI
                                              └──────────────────→ Callbacks en vivo
```

---

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| Microcontrolador | Arduino UNO (ATmega328P) |
| Firmware | C++ (PlatformIO + framework Arduino) |
| Comunicación | Serial UART 9600 bps |
| Backend | Python 3.10+ · `pyserial` · `sqlite3` |
| Base de datos | SQLite 3 |
| GUI | CustomTkinter · Matplotlib · Pillow |
| IDE | VS Code + PlatformIO IDE |

---

## Componentes de hardware

### Lista de materiales (BOM)

| Componente | Función | Pin Arduino | Voltaje | Notas |
|---|---|---|---|---|
| **RFID-RC522** | Control de acceso (UID de tarjeta/llavero) | D10(SS) D13(SCK) D11(MOSI) D12(MISO) D8(RST) | **3.3 V** | SPI — nunca conectar a 5 V |
| **MQ-7** | Sensor de monóxido de carbono | A0 (analógico) | 5 V | Requiere precalentamiento 60-120 s |
| **PIR HC-SR501** | Detección de movimiento/presencia | D5 (digital) | 5 V | Rango 5-10 m; 30-60 s de estabilización |
| **Servo SG90** | Puerta electromecánica (0° cerrada / 30° abierta) | D6 (PWM) | 5 V externo | Fuente externa obligatoria |
| **Buzzer activo** | Alarma sonora multi-evento | D7 (digital) | 5 V | Gas CO (3 s) e intrusión (5 s) |
| **Ventilador DC 5 V** | Ventilación forzada sobre umbral CO | D9 vía transistor | 5 V externo | Controlado por 2N2222 + diodo 1N4007 |
| **Transistor 2N2222** | Interruptor para ventilador | Base→D9+220 Ω | — | Pin Arduino: máx. 40 mA |
| **Diodo 1N4007** | Protección flyback del motor | Cátodo→5 V Ánodo→Colector | — | Evita picos de tensión inversa |

### Advertencias críticas de hardware

> **RC522** — conectar VCC al pin de **3.3 V** del Arduino, nunca al de 5 V. El módulo se daña de forma permanente.

> **Servo y ventilador** — alimentar desde fuente externa de 5 V. Compartir GND con el Arduino. Sin esto el Arduino se reinicia.

> **MQ-7** — no interpretar lecturas durante los primeros 60-120 segundos tras encendido. El firmware gestiona este periodo automáticamente.

### Diagrama de pines

```
Arduino UNO
├── 3.3V ──→ RC522 (VCC)
├── GND  ──→ RC522, MQ-7, PIR, Buzzer, GND externo
├── 5V   ──→ MQ-7 (VCC), PIR (VCC)
├── A0   ──→ MQ-7 (AOUT)
├── D5   ──→ PIR (OUT)
├── D6~  ──→ Servo (signal)
├── D7   ──→ Buzzer (+)
├── D8   ──→ RC522 (RST)
├── D9~  ──→ 2N2222 (Base via 220 Ω)
├── D10  ──→ RC522 (SS/SDA)
├── D11  ──→ RC522 (MOSI)
├── D12  ──→ RC522 (MISO)
└── D13  ──→ RC522 (SCK)

Fuente externa 5V
├── (+)  ──→ Servo (VCC), Ventilador (+), 1N4007 (Cátodo)
└── GND  ──→ GND Arduino (común obligatorio)
```

---

## Estructura del repositorio

```
aut_final_project/
│
├── firmware/                        # Código Arduino (C++)
│   ├── 01_pruebas_individuales/     # Tests por componente
│   │   ├── test_buzzer/
│   │   ├── test_rc522/
│   │   ├── test_mq7/
│   │   ├── test_pir/
│   │   ├── test_servo/
│   │   └── test_ventilador/
│   └── 02_integrado/
│       └── simacad_fase1/           # Sketch principal
│           └── simacad_fase1.cpp
│
├── backend/                         # Python
│   ├── config.py                    # Constantes (puerto, baudios, umbrales)
│   ├── database.py                  # ORM SQLite (3 tablas, índices, queries)
│   └── serial_reader.py             # Lector serial + simulación
│
├── gui/                             # Interfaz gráfica
│   └── app.py                       # CustomTkinter + Matplotlib
│
├── database/                        # Generada en runtime
│   └── simacad.db                   # (creada automáticamente)
│
├── docs/                            # Documentación técnica
│   ├── PLANTEAMIENTO_PROBLEMA.md    # Requisitos funcionales y protocolo serial
│   └── GUIA_CONEXIONES.md           # Guía de cableado cable por cable
│
├── platformio.ini                   # Configuración PlatformIO (7 entornos)
├── requirements.txt                 # Dependencias Python
└── run_simacad.py                   # Punto de entrada de la aplicación
```

---

## Instalación

### Requisitos previos

| Herramienta | Versión mínima | Uso |
|---|---|---|
| [VS Code](https://code.visualstudio.com/) | cualquier | IDE principal |
| [PlatformIO IDE](https://platformio.org/install/ide?install=vscode) | cualquier | compilar y subir firmware |
| [Python](https://www.python.org/downloads/) | 3.10+ | backend y GUI |
| Driver CH340 o CP210x | — | según el chip USB-Serial del Arduino |

---

### Firmware (Arduino)

**1. Clonar el repositorio**

```bash
git clone <url-del-repositorio>
cd aut_final_project
```

**2. Abrir en VS Code con PlatformIO**

Abrir la carpeta raíz. PlatformIO detecta `platformio.ini` automáticamente y descarga las librerías.

**3. Seleccionar el entorno de compilación**

| Entorno | Descripción |
|---|---|
| `simacad_fase1` | Sketch integrado completo (producción) |
| `test_buzzer` | Prueba individual — comenzar aquí para validar el entorno |
| `test_rc522` | Prueba del lector RFID (muestra UIDs) |
| `test_mq7` | Prueba del sensor CO con precalentamiento |
| `test_pir` | Prueba del detector de movimiento |
| `test_servo` | Prueba de la puerta (servo) |
| `test_ventilador` | Prueba del ventilador vía transistor |

**4. Registrar los UIDs de las tarjetas RFID**

Subir `test_rc522` y acercar cada tarjeta al lector. Anotar el UID del monitor serial.

En `firmware/02_integrado/simacad_fase1/simacad_fase1.cpp`, editar la lista blanca:

```cpp
String listaBlanca[N_AUTORIZADOS] = { "A5 C4 D0 65", "75 BA A9 43" };
```

**5. Verificar por monitor serial (9600 bps)**

Salida esperada al iniciar `simacad_fase1`:
```
# SIMACAD v2.0 INICIO
# DATA,co_adc,pir_raw,pir_armado,personas_dentro
DATA,280,0,1,0
DATA,285,0,1,0
```

---

### Backend y GUI (Python)

**1. Crear entorno virtual**

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / Mac
source venv/bin/activate
```

**2. Instalar dependencias**

```bash
pip install -r requirements.txt
```

| Paquete | Uso |
|---|---|
| `customtkinter` | GUI moderna con dark mode |
| `pyserial` | Lectura del puerto serial |
| `matplotlib` | Gráficos en tiempo real e históricos |
| `Pillow` | Procesamiento de imágenes |

**3. Configurar el puerto serial**

Editar [backend/config.py](backend/config.py):

```python
SERIAL_PORT = "COM12"   # <- cambiar al puerto real del Arduino
SERIAL_BAUD = 9600
```

En Windows: Administrador de dispositivos → Puertos (COM y LPT).  
En Linux: `ls /dev/ttyUSB*` o `ls /dev/ttyACM*`.

**4. Ejecutar la aplicación**

```bash
python run_simacad.py
```

La base de datos se crea automáticamente en `database/simacad.db`.

**5. Modo simulación (sin hardware)**

Si no hay Arduino disponible:
```
Pestaña Configuración → "Iniciar simulación"
```
El simulador genera datos realistas: CO variable con picos, eventos RFID aleatorios, detección PIR ocasional y alarmas automáticas.

---

## Uso del sistema

### Con hardware (flujo normal)

1. Conectar el Arduino con el firmware `simacad_fase1` cargado
2. Energizar la fuente externa de 5 V (servo + ventilador)
3. Esperar 60-120 segundos de precalentamiento del MQ-7
4. Ejecutar `python run_simacad.py`
5. Seleccionar el puerto COM en la pestaña Configuración y conectar

### Control de acceso RFID

| Acción | Resultado |
|---|---|
| Tarjeta autorizada (recinto vacío) | ENTRADA registrada, servo abre 5 s, PIR desarmado |
| Tarjeta autorizada (persona adentro) | SALIDA registrada, servo abre 5 s, PIR se rearma en 7 s |
| Tarjeta NO autorizada | DENEGADO registrado, triple bip, servo cerrado |

### Alarmas automáticas

| Condición | Respuesta |
|---|---|
| CO > 400 ADC | Ventilador ON, buzzer 3 s, alarma INICIO en BD, popup en GUI |
| CO ≤ 400 ADC (tras alarma) | Ventilador OFF, alarma FIN en BD |
| PIR = 1 y PIR armado | Buzzer 5 s, alarma INTRUSION en BD, alerta roja en GUI |
| PIR = 0 (tras intrusión) | Alarma FIN en BD |

---

## Interfaz gráfica (SCADA)

La GUI está organizada en cuatro pestañas:

| Pestaña | Contenido |
|---|---|
| **Dashboard** | Métricas en vivo (CO, PIR, personas dentro), gráfico de CO en tiempo real, eventos recientes |
| **Histórico** | Filtro por fechas, tablas de lecturas ambientales, accesos y alarmas |
| **Estadísticas** | KPIs del día, CO por hora, accesos por día, distribución de alarmas, histograma |
| **Configuración** | Puerto COM, conexión/desconexión, modo simulación, info de la base de datos |

---

## Protocolo serial

El firmware emite líneas CSV por el puerto serial a 9600 bps.

```
DATA,<co_adc>,<pir_raw>,<pir_armado>,<personas_dentro>
ACCESS,<uid>,<credencial>,<accion>,<personas_dentro>
ALARM,<tipo>,<severidad>,<estado>
# <comentario — ignorado por el parser>
```

### Ejemplos

```
DATA,312,0,1,0
ACCESS,A5C4D065,TARJETA,ENTRADA,1
ALARM,GAS,ALTA,INICIO
DATA,380,0,0,1
ALARM,GAS,ALTA,FIN
ACCESS,A5C4D065,TARJETA,SALIDA,0
ALARM,INTRUSION,ALTA,INICIO
ALARM,INTRUSION,ALTA,FIN
ACCESS,DEADBEEF,DESCONOCIDO,DENEGADO,0
```

### Campos

| Campo | Tipo | Valores |
|---|---|---|
| `co_adc` | int 0-1023 | Lectura ADC del MQ-7; > 400 = alarma |
| `pir_raw` | 0/1 | Estado físico del sensor |
| `pir_armado` | 0/1 | 0 = desactivado mientras hay personas adentro |
| `personas_dentro` | int ≥ 0 | Contador de ocupantes activos |
| `uid` | hex sin espacios | UID de 4 bytes leído por RC522 |
| `credencial` | string | TARJETA, LLAVERO o DESCONOCIDO |
| `accion` | string | ENTRADA, SALIDA o DENEGADO |
| `tipo` | string | GAS o INTRUSION |
| `severidad` | string | ALTA |
| `estado` | string | INICIO o FIN |

---

## Base de datos

SQLite, creada automáticamente en `database/simacad.db`.

### Esquema

**`lecturas_ambientales`** — lectura periódica cada 2 s

| Campo | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | Autoincremental |
| timestamp | REAL | Unix timestamp |
| fecha / hora / dia_semana | TEXT | Desglose legible |
| co_adc | INTEGER | Valor ADC 0-1023 |
| pir_raw | INTEGER | 0/1 |
| pir_armado | INTEGER | 0/1 |
| personas_dentro | INTEGER | Contador de ocupantes |

**`eventos_acceso`** — por cada scan RFID

| Campo | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | Autoincremental |
| timestamp | REAL | Unix timestamp |
| uid_rfid | TEXT | UID hex |
| credencial | TEXT | Nombre del usuario o DESCONOCIDO |
| accion | TEXT | ENTRADA, SALIDA o DENEGADO |
| personas_dentro | INTEGER | Ocupantes tras el evento |

**`alarmas`** — por cada evento GAS o INTRUSION

| Campo | Tipo | Descripción |
|---|---|---|
| id | INTEGER PK | Autoincremental |
| timestamp_inicio / timestamp_fin | REAL | Inicio y fin (fin = NULL si activa) |
| tipo | TEXT | GAS o INTRUSION |
| severidad | TEXT | ALTA |
| duracion_seg | REAL | Calculada al cerrar |
| reconocida | INTEGER | 0/1 |

---

## Troubleshooting

| Problema | Causa probable | Solución |
|---|---|---|
| Arduino se reinicia al mover el servo | Servo alimentado desde el Arduino | Usar fuente externa de 5 V con GND común |
| RC522 no detecta tarjetas | VCC a 5 V o mala conexión SPI | Verificar VCC en 3.3 V; revisar SS/SCK/MOSI/MISO/RST |
| MQ-7 siempre en 0 o 1023 | Cable suelto o sin precalentamiento | Verificar AOUT en A0; esperar 60-120 s |
| PIR dispara sin movimiento | Periodo de estabilización activo | Esperar 60 s tras encendido |
| GUI no conecta al Arduino | Puerto COM incorrecto | Administrador de dispositivos → Puertos |
| `ModuleNotFoundError` | Dependencias no instaladas | `pip install -r requirements.txt` con el entorno activado |
| Base de datos no se crea | Carpeta `database/` inexistente | `mkdir database` en la raíz del proyecto |

---

## Configuración avanzada

Los parámetros del sistema se centralizan en [backend/config.py](backend/config.py):

```python
SERIAL_PORT   = "COM12"   # Puerto serial del Arduino
SERIAL_BAUD   = 9600      # Velocidad de comunicación
CO_THRESHOLD  = 400       # Umbral de alarma (ADC 0-1023)
GRAPH_POINTS  = 60        # Puntos en el gráfico en tiempo real
WARMUP_SEC    = 120       # Segundos de precalentamiento MQ-7
```

El umbral `CO_THRESHOLD` también está definido en el firmware (`simacad_fase1.cpp`, constante `CO_UMBRAL`). Ambos valores deben coincidir.

---

## Normas de referencia

- **ASHRAE TC 9.9** — *Thermal Guidelines for Data Processing Environments*
- **IEC 62443** — Seguridad en sistemas de control industrial
- **NFPA 72** — Código Nacional de Alarmas de Incendio y Señalización

---

## Autor

**Daniel Felipe Franco Rincón**  
daniel.franco.rincon@gmail.com  
Universidad de Caldas — G8F0223 Automatización y Control de Procesos
