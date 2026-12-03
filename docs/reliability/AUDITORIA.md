# Auditoría inicial del motor

Actualización: se localizaron y consultaron el plan maestro en la raíz y el manuscrito bajo `C:\Universidad\Tesis Maestria`. Las filas posteriores son de la auditoría inicial; las capacidades añadidas y sus límites se detallan en ENGINE_CONTRACT.md y VALIDACION.md.

Base: `661d325677d4504125edef8d2e2933e9247217cd`; rama `codex/motor-opendss-confiabilidad`. Python local 3.12.16, AltDSS 0.2.4 y DSS-Python 0.15.7 en `.venv`. Las versiones declaradas por el proyecto admiten esas versiones; las imágenes emplean sus archivos lock.

| Estado | Capacidad y evidencia |
|---|---|
| EXISTENTE | Cada instancia de `OpenDSSContextEngine` crea un contexto con `altdss.NewContext()`; el worker conserva el motor en `LocalExecutionSession` y serializa operaciones con un lock. |
| EXISTENTE | Snapshot y QSTS usan el mismo motor; `begin_qsts` inicializa una secuencia y `advance_qsts` avanza de forma secuencial. |
| EXISTENTE | `/simulations/{session_id}/qsts/interactive` ofrece inicio, estado, paso, ejecución automática, pausa, reanudación y resultados; existen controles de interruptores y participantes. La autorización se verifica en el servidor. |
| EXISTENTE | `/models/upload` y `/models/custom` están restringidos a administradores. La preparación del worker resuelve el master y genera comandos validados para modelos personalizados; el almacenamiento debe estar disponible para API y worker. |
| NUEVO | `packages/simulation_core/thermal_history.py` calcula exposición y una tasa ajustada experimental con calibración proporcionada. Todavía no está conectado al API ni a QSTS. |
| NO DISPONIBLE | Cálculo nativo de confiabilidad expuesto, comprobación de cobertura de zonas, telemetría por activo/tiempo, consignas DER y contrato nuevo. |

IEEE13 está disponible en el repositorio, pero no se han verificado los clientes ni la protección necesarios para el caso del manuscrito. El plan maestro y el manuscrito no se localizaron en la carpeta indicada; no se les atribuyen fórmulas. La documentación oficial [AltDSS EnergyMeter](https://dss-extensions.org/AltDSS-Python/apidocs/altdss/altdss.EnergyMeter.html) describe `DoReliabilityCalc`; [OpenDSS](https://opendss.epri.com/MetersFFloatInterface1.html) indica que SAIDI y SAIFI son zonales y requieren ejecutar primero el cálculo.
