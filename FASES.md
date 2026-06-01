# FASES.md — Plan de Desarrollo del Proyecto
## SIMACAD-Edge · Sistema Integrado de Monitoreo Ambiental y Control de Acceso para Data Centers de Borde

**Curso:** G8F0223 — Automatización y Control de Procesos · Universidad de Caldas  
**Plataforma:** Arduino UNO + protoboard · Python · SQLite · CustomTkinter

---

## Resumen de fases

| # | Fase | Objetivo | Entregable principal |
|---|------|----------|----------------------|
| 1 | Definición del problema y requisitos | Delimitar el sistema, sus variables y sus casos de uso | Documento de requisitos funcionales y protocolo serial |
| 2 | Configuración del entorno de desarrollo | Dejar listo el toolchain antes de escribir una línea de código | PlatformIO + Python funcionales, estructura de carpetas creada |
| 3 | Pruebas individuales de componentes | Verificar que cada sensor y actuador responde correctamente | Un sketch de diagnóstico por componente |
| 4 | Firmware integrado | Unir todos los componentes en un único sketch con lógica completa | `simacad_fase1.cpp` con protocolo serial `DATA/ACCESS/ALARM` |
| 5 | Base de datos y backend | Capturar el flujo serial y persistirlo con timestamp en SQLite | Script intermediario + esquema de BD poblándose en tiempo real |
| 6 | Interfaz gráfica (SCADA/HMI) | Visualizar tiempo real, histórico, alarmas y accesos | Dashboard funcional que lee de la BD |
| 7 | Prueba integrada del sistema | Validar el flujo completo Hardware → Serial → BD → GUI | Sistema completo operando sin errores durante una sesión continua |
| 8 | Documentación final | Redactar el informe académico con datos y figuras reales | Informe UCaldas en formato APA 7 |

---

# FASE 1 — Definición del problema y requisitos

## Objetivo
Delimitar con precisión qué debe hacer el sistema, qué sensores y actuadores se necesitan, qué variables se van a medir y controlar, y cuál es el "contrato" de datos entre el firmware y el software.

## Actividades
1. Identificar los tres riesgos a cubrir: acceso no autorizado, acumulación de CO, intrusión.
2. Seleccionar los componentes que representan cada función (RFID, MQ-7, PIR, servo, buzzer, ventilador).
3. Definir la lógica de eventos: cuándo se abre la puerta, cuándo se activa el buzzer, cuándo se enciende el ventilador.
4. Diseñar el protocolo serial (`DATA / ACCESS / ALARM`) que conectará el firmware con la base de datos.
5. Documentar los requisitos funcionales (RF) y no funcionales (RNF).

## Entregables
- `docs/PLANTEAMIENTO_PROBLEMA.md` — requisitos, protocolo serial, arquitectura del sistema.
- Mapa de pines definitivo (sin conflictos entre SPI, PWM y señales digitales).

## Criterio de cierre
Los requisitos funcionales están escritos con un ID, una descripción y un criterio de verificación. El protocolo serial está completamente especificado campo por campo. No hay ambigüedad sobre cómo el firmware va a comunicarse con Python.

---

# FASE 2 — Configuración del entorno de desarrollo

## Objetivo
Dejar instalado y funcionando el toolchain completo antes de escribir código funcional. Un entorno mal configurado al inicio genera errores difíciles de diagnosticar más adelante.

## Actividades
1. Instalar VS Code + extensión PlatformIO IDE.
2. Crear la estructura de carpetas del proyecto (`firmware/`, `backend/`, `database/`, `gui/`, `docs/`).
3. Configurar `platformio.ini` con los entornos de compilación para el sketch integrado y cada prueba individual.
4. Instalar Python 3.10+ y crear el entorno virtual.
5. Instalar el driver USB-Serial del Arduino (CH340 o CP210x según el modelo).
6. Verificar que PlatformIO puede compilar y subir un sketch mínimo al Arduino.

## Entregables
- `platformio.ini` con los siete entornos definidos.
- `requirements.txt` con las dependencias Python.
- Estructura de carpetas creada y subida al repositorio.

## Criterio de cierre
El comando `pio run -e test_buzzer` compila sin errores. `python -c "import serial, customtkinter, matplotlib"` no lanza `ModuleNotFoundError`.

---

# FASE 3 — Pruebas individuales de componentes

## Objetivo
Verificar que cada componente físico funciona correctamente de forma aislada, antes de integrarlo en el sketch completo. Si algo falla en el integrado, la causa se reduce a la interacción entre componentes, no a un componente defectuoso.

## Orden de pruebas (no negociable)

| # | Sketch | Qué verifica | Dato crítico a anotar |
|---|--------|--------------|----------------------|
| 1 | `test_buzzer` | Buzzer activo suena con HIGH en D7 | Confirma que el entorno compila y sube correctamente |
| 2 | `test_rc522` | El lector RFID lee el UID de tarjeta y llavero | **UID real** de cada credencial (para la lista blanca) |
| 3 | `test_mq7` | MQ-7 entrega valor ADC estable tras precalentamiento | **Valor ADC en reposo** (base para calibrar umbral CO) |
| 4 | `test_pir` | PIR detecta movimiento tras estabilización | Confirmar tiempo de respuesta y ausencia de falsas alarmas |
| 5 | `test_servo` | Servo barre 0°–30° sin resetear el Arduino | Confirmar que la fuente externa evita reinicios |
| 6 | `test_ventilador` | Ventilador enciende/apaga vía transistor 2N2222 | Confirmar que el transistor no se calienta excesivamente |

## Advertencias eléctricas
- RC522 a **3.3 V**, nunca a 5 V.
- Servo con **fuente externa** de 5 V y GND común con el Arduino.
- Ventilador **siempre** vía transistor 2N2222 + diodo flyback 1N4007.
- MQ-7: esperar mínimo **60 s** de precalentamiento antes de leer.

## Criterio de cierre
Los seis sketches de prueba producen salidas coherentes en el Monitor Serial (9600 bps). Los UIDs reales y el valor ADC en reposo del MQ-7 están anotados.

---

# FASE 4 — Firmware integrado

## Objetivo
Unir todos los componentes en un único sketch con la lógica de negocio completa: control de acceso, detección de gas, detección de intrusos y emisión del protocolo serial definido en la Fase 1.

## Lógica implementada

### Control de acceso (RFID → Servo)
- **ENTRADA**: primer scan de credencial autorizada → servo abre 30° durante 5 s, PIR se desactiva.
- **SALIDA**: segundo scan de la misma credencial → servo abre 30° durante 5 s; si nadie queda dentro, PIR se reactiva 7 s después.
- **DENEGADO**: credencial no reconocida → triple bip, puerta cerrada.
- Tarjeta y llavero se rastrean independientemente; el PIR solo se reactiva cuando `personas_dentro == 0`.

### Detección de gas (MQ-7 → Ventilador + Buzzer)
- Si `co_adc > CO_UMBRAL`: ventilador ON + buzzer 3 s + `ALARM,GAS,ALTA,INICIO`.
- Cuando `co_adc ≤ CO_UMBRAL`: ventilador OFF + `ALARM,GAS,ALTA,FIN`.

### Detección de intrusos (PIR → Buzzer)
- PIR activo solo cuando no hay nadie dentro y la puerta está cerrada.
- Movimiento detectado → buzzer 5 s + `ALARM,INTRUSION,ALTA,INICIO`.
- PIR en LOW → `ALARM,INTRUSION,ALTA,FIN`.

### Lógica no bloqueante
Ningún actuador usa `delay()` en las rutas críticas. Los temporizadores se gestionan con `millis()` para que el loop principal nunca se detenga.

## Personalización antes de subir
| Qué | Variable en el código | Cómo se obtiene |
|-----|-----------------------|-----------------|
| UID de tarjeta | `listaBlanca[0]` | Resultado de `test_rc522` |
| UID de llavero | `listaBlanca[1]` | Resultado de `test_rc522` |
| Umbral de CO | `CO_UMBRAL` (default 400) | Valor ADC en reposo del MQ-7 precalentado |

## Criterio de cierre
- Los tres sensores entregan lecturas coherentes por Serial.
- El servo abre/cierra (0°–30°) y el buzzer suena ante eventos.
- El ventilador enciende/apaga vía transistor sin calentar el Arduino.
- El RFID distingue tarjeta autorizada, llavero autorizado y credencial denegada.
- Las líneas `DATA / ACCESS / ALARM` salen bien formadas y estables.
- El Arduino no se reinicia al mover el servo ni al encender el ventilador.

---

# FASE 5 — Base de datos y backend

## Objetivo
Capturar el flujo serial del firmware y persistirlo con timestamp en una base de datos SQLite, lista para ser consumida por la interfaz gráfica.

## Flujo de datos
```
Arduino ──(USB/Serial)──► serial_reader.py ──► SQLite (simacad.db)
                                │
                                └─ parsea líneas DATA / ACCESS / ALARM
```

## Esquema de base de datos

Tres tablas, cada registro con `timestamp`:

```
lecturas_ambientales(id, timestamp, fecha, hora, dia_semana, co_adc, pir_raw, pir_armado, personas_dentro)
eventos_acceso(id, timestamp, fecha, hora, dia_semana, uid_rfid, credencial, accion, personas_dentro)
alarmas(id, timestamp_inicio, timestamp_fin, tipo, severidad, duracion_seg, reconocida)
```

## Componentes implementados
- `backend/config.py` — constantes del sistema (puerto, baudios, umbrales).
- `backend/database.py` — ORM SQLite: creación de tablas, índices, inserción y consultas.
- `backend/serial_reader.py` — lector serial, parser por prefijo y modo simulación.

## Criterio de cierre
- La BD se puebla de forma continua mientras el Arduino transmite.
- Las tres tablas reciben los datos correctos según el tipo de línea.
- Cada registro tiene timestamp.
- El proceso resiste líneas malformadas y reconexión del puerto.

---

# FASE 6 — Interfaz gráfica (SCADA/HMI)

## Objetivo
Una GUI de supervisión que lea de la BD (Fase 5) y muestre tiempo real, histórico, alarmas y accesos.

## Componentes de la GUI (`gui/app.py`)

| Pestaña | Contenido |
|---------|-----------|
| **Dashboard** | Métricas en vivo (CO, PIR, personas), gráfico de CO en tiempo real, panel de eventos recientes |
| **Histórico** | Filtro por rango de fechas, tablas de lecturas, accesos y alarmas con coloreado por severidad |
| **Estadísticas** | KPIs del día, CO promedio por hora, accesos por día, distribución de alarmas, histograma |
| **Configuración** | Selector de puerto COM, conectar/desconectar, modo simulación, info de la BD |

## Criterio de cierre
- El dashboard muestra el último valor en vivo y se actualiza automáticamente.
- Las tablas históricas consultan correctamente la BD.
- El modo simulación genera datos realistas sin hardware conectado.

---

# FASE 7 — Prueba integrada del sistema

## Objetivo
Validar el flujo completo end-to-end: Hardware → Serial → Backend → BD → GUI, incluyendo los casos de uso críticos y escenarios de fallo.

## Casos de prueba

| ID | Caso | Resultado esperado |
|----|------|--------------------|
| P-01 | Acercar tarjeta autorizada (recinto vacío) | ENTRADA en BD, servo abre, PIR desarmado, evento en GUI |
| P-02 | Acercar misma tarjeta (para salir) | SALIDA en BD, servo abre, PIR se rearma en 7 s |
| P-03 | Acercar tarjeta no registrada | DENEGADO en BD, triple bip, sin apertura |
| P-04 | Exponer MQ-7 a fuente de CO | Ventilador ON, buzzer 3 s, alarma INICIO en BD y GUI |
| P-05 | Retirar fuente de CO | Ventilador OFF, alarma FIN en BD |
| P-06 | Movimiento con recinto vacío | Buzzer 5 s, alarma INTRUSION en BD y GUI |
| P-07 | Desconectar Arduino con GUI abierta | El proceso no se cae; reconecta al enchufar |
| P-08 | Líneas malformadas en Serial | El parser descarta sin lanzar excepción |

## Criterio de cierre
Todos los casos de prueba pasan. El sistema funciona de forma continua durante al menos 10 minutos sin errores ni reinicios.

---

# FASE 8 — Documentación final

## Objetivo
Redactar el informe académico siguiendo el esquema UCaldas, con datos y figuras reales del sistema ya funcionando.

## Por qué va al final
Con las fases anteriores completadas se cuenta con material real: el esquema de conexiones (Fase 3-4), capturas de la BD poblándose (Fase 5), capturas del dashboard y tendencias (Fase 6). Redactar antes obligaría a inventar o rehacer.

## Estructura del informe (esquema UCaldas)

Portada · Tabla de contenido · Tabla de figuras · Tabla de anexos · Introducción · Objetivos (1 general + específicos) · Definiciones · Descripción de la planta/maqueta · Proceso a automatizar · Diagrama de proceso · Variables a controlar · Maquinaria · Instrumentación · Plano de planta con nomenclatura ISA · Actualidad de la automatización · PESTLE · Conclusiones · Referencias APA 7.

## Reglas de formato
- Normas **APA 7.ª ed.**, márgenes 2.54 cm, interlineado doble, **sangría francesa** en referencias.
- No inventar citas: confirmar metadatos (ASHRAE TC 9.9, datasheets) antes de citar.

## Criterio de cierre
- Todas las secciones redactadas con figuras reales insertadas.
- Referencias verificadas en APA 7 con sangría francesa.
- Conclusiones reflejan los objetivos planteados.
