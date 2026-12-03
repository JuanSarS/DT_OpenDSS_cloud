# Motor: implementación y verificación del 3 de diciembre de 2026

Rama `codex/motor-opendss-confiabilidad`, inicio limpio en
`a42646b0c3e8cc24f07e4dfbe06cfd10ec05287f`. Primer commit local `4bc07cf`;
el commit que contiene este informe añade trazabilidad y exposición por activo.
No se hizo push, merge, despliegue ni cambios AWS.

## Cambios por archivo

| Archivo | Cambio |
| --- | --- |
| `packages/simulation_core/reliability.py` | Lectura de propiedades explícitas compiladas; líneas y transformadores; zonas radiales disjuntas, cobertura y ponderación por clientes; restauración de overrides. |
| `packages/simulation_core/engine.py` | SOC antes/después de Solve diario, potencia y parámetros Storage; PV observado; devanados y terminales; ratings con procedencia; exposición acumulada; huella semántica y versión. |
| `packages/contracts/reliability.py` | Datos faltantes estructurados, zonas, procedencia, parámetros y trazabilidad. |
| `packages/contracts/models.py` | Campos aditivos de telemetría, validación inicial del modelo y estado físico. |
| `packages/contracts/interactive.py` | Inputs de confiabilidad opcionales y Storage inmediato con kWh, capacidad y duración cero. |
| `services/simulation_worker/executor.py` | Evaluación en el contexto afiliado y validación del modelo congelada antes de overrides. |
| `services/api_manager/api/routes/interactive.py` | HTTP 422 con MISSING_MODEL_DATA; se conservan permisos y contratos previos. |
| `tests/test_physical_storage_transformer.py`, fixture `transformer_storage.dss` | Circuito experimental completo, sensibilidad nativa, falta de FaultRate, 24 h/48 intervalos, reserva/saturación y dos contextos equivalentes. |
| `tests/test_interactive_qsts.py` | API directa y pool HTTP: SOC posterior, transformador y errores estructurados. |
| `ENGINE_CONTRACT.md`, `docs/codex/STATUS.md` | Contrato y continuidad. |

No se retiraron módulos ni datos históricos. Se corrigió estilo solo en archivos
modificados. Cada simulación mantiene un contexto; cada paso continúa siendo secuencial.

## Matriz de requisitos y evidencia

| Requisito | Estado | Prueba / evidencia |
| --- | --- | --- |
| Transformador habilitado y tasas nativas | PASS | `test_transformer_native_reliability_and_precise_missing_data` |
| Datos desde DSS, sin repetirlos en cada petición | PASS | `test_model_native_transformer_storage_api_and_missing_fields`, local y pool HTTP |
| Falta de propiedad explícita | PASS | FaultRate ausente: MISSING_MODEL_DATA, elemento/campo/unidad y source_file null |
| Varias zonas | PASS | `test_disjoint_meter_zones_are_weighted_by_customers`; cobertura de ramas/cargas y sin agregación de zonas solapadas |
| QSTS 24 h, carga/descarga/reserva/saturación/reposo | PASS | `qsts_24h.json`; 48 intervalos de 30 min, SOC de 50 a 100 kWh |
| No doble integración al aplicar/consultar | PASS | Dos SolveSnap por intervalo mantienen la energía antes del Solve diario |
| Aislamiento y mismo estado inicial | PASS | Dos contextos reproducen exactamente la trayectoria Storage |
| REST/worker, roles, idempotencia, pérdida de contexto | PASS | Suite `test_interactive_qsts.py` y regresión existente |
| Telemetría líneas/transformadores/Storage/PV | PASS | JSON de 24 h; V, pu, A, kW, kvar, kVA, kWh y % |
| Todas las pruebas Python | PASS | `106 passed, 1 warning`; `docs/evidence/20261203_physical/pytest.log` |
| Ruff archivos modificados | PASS | Ruff con reglas vigentes, todos los archivos Python de este cambio |
| Ruff global | FAIL | 122 diagnósticos restantes; comparación con a42646b encuentra los mismos 122 y cero firmas nuevas. `ruff_global_summary.json`. |
| JS motor | PASS | `node --check services/frontend/static/js/app.js` y `interactive.js` |
| Hot-spot/envejecimiento calibrado | BLOCKED | Sin parámetros térmicos del alimentador; respuesta NOT_EVALUATED |
| AWS / failover interactivo con continuidad física | NOT_RUN | No se despliega. La pérdida del contexto sigue requiriendo reinicio explícito. |

## Reproducción en Windows

Desde `C:\Universidad\Monitoria\DT_OpenDSS_cloud`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q -p no:faulthandler
.\.venv\Scripts\python.exe -m pytest tests/test_physical_storage_transformer.py -q
```

Las pruebas asyncio/TestClient requieren loopback permitido. El sandbox inicial
bloqueó socketpair de Windows; la ejecución local fuera de él pasó. No se instaló
ni actualizó ninguna dependencia. Para Ruff se utilizó el ejecutable ya existente
en `C:\Universidad\Maestria\DERMS_TKG_reliability\.venv\Scripts\ruff.exe`.

La demo integrada de DERMS se reproduce con su prueba
`tests/test_operational_motor_demo.py`, configurando MOTOR_REPO a esta carpeta.
Los JSON de esta carpeta de evidencia son experimentales, no resultados científicos.

## Fuentes y límites

Se leyó `C:/Universidad/Tesis Maestria/Quantifying_DERMS_performance_v0.docx`,
tablas I–II y ecuaciones 1–4. Su método relaciona exposición, envejecimiento/tasas
y evaluación posterior; no se trasladaron tasas ni los 1.396 clientes a IEEE13.
No se implementó su calibración sin perfiles, temperaturas y datos originales.
El ajuste lineal experimental previo conserva esa etiqueta; no se identifica con
las ecuaciones del manuscrito. El plan maestro anterior proponía optimizar índices;
prevalece la solicitud actual de objetivo operativo.

La autoridad nativa está documentada en
[EPRI DoReliabilityCalc](https://opendss.epri.com/DoReliabilityCalc.html),
[Storage](https://opendss.epri.com/Storage.html),
[DSS-Extensions Transformer](https://dss-extensions.org/dss-format/Transformer.html).
[Noreña y Perez](https://www.mdpi.com/1996-1073/19/8/1982) se utilizó únicamente
como referencia de arquitectura/desempeño cloud (DPsim/VILLAS).

La validación inicial de ModelSummary acredita propiedades, no todas las zonas
ni la selectividad de protecciones. La evaluación requiere alguna protección
habilitada y comprueba radialidad y cobertura; la coordinación completa de cada
fusible/reconectador en redes reales requiere estudio adicional. La procedencia de
archivo por propiedad no está disponible en Obj_ToJSON; no se inventa. La huella
no cubre perfiles externos. Los ratings heredados sin procedencia acreditable
quedan UNVERIFIED/null. No se certifica aislamiento hostil del intérprete DSS.

El cierre científico completo sigue BLOCKED por datos externos. El software
funcional y sus pruebas locales quedan disponibles para revisión.
