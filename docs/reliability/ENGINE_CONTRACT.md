# Contrato experimental para DERMS_TKG

## Revisión 2026-12-03 (aditiva)

Las respuestas de confiabilidad y el resumen de modelo incluyen `engine_version`
y `model_fingerprint` SHA-256 de las definiciones explícitas compiladas. Su alcance
se declara en `fingerprint_scope`: no incluye el contenido de perfiles externos.
Telemetría señala `rating_provenance`; un rating por defecto o heredado cuya
procedencia no acredita AltDSS queda sin utilización certificada (`null`).
Cada rama con rating acreditado incorpora `overload`, `overload_intensity_pu` y
`overload_hours` acumuladas dentro de la ejecución. No se extrapolan a un año.

`POST .../reliability/evaluate` permite omitir `inputs`: `{"run_id":"<uuid>"}`.
El worker lee tasas de líneas y transformadores, reparación, permanencia y clientes
del modelo compilado. Guarda la validación al cargar, antes de cualquier override.
AltDSS `Obj_ToJSON(0)` identifica propiedades explícitas incluso en Redirect/Compile;
no acredita valores por defecto ni inventa archivo de origen (`source_file: null`).
Si faltan datos devuelve HTTP 422 con `detail.status: MISSING_MODEL_DATA` y
`missing: [{element,field,expected_unit,source_file,reason}]`.
Los overrides anteriores siguen admitidos con procedencia `caller_supplied_override`.
`parameters` contiene las tasas efectivas usadas, `zones` los resultados nativos.
Se comprueba radialidad, cobertura de cargas y ramas y ausencia de solapamiento.
Zonas disjuntas se agregan ponderando por clientes; `zone` conserva el resultado
compatible. Sigue siendo una evaluación anual, no un índice instantáneo QSTS.

`GET /simulations/{session_id}` incluye `model_summary.model_validation`, disponible
antes del QSTS. Su alcance son propiedades explícitas; no certifica aún las zonas
(`zone_validation: NOT_EVALUATED`). La evaluación nativa valida las zonas.

Con `telemetry: true`, `assets` incorpora transformadores: `asset_type`, `windings`
(conexión, kV, kVA, kVA observado, corrientes A y utilización por devanado),
y `terminals` con corrientes A, tensiones V/pu y potencia kW/kvar por terminal.
La utilización del transformador es el máximo de suma de |S_fase| / kVA nominal
de cada devanado; no se compara A con kVA. Líneas también incluyen `terminals`.
`transformer_thermal_ageing: NOT_EVALUATED` no impide usar tasas explícitas.

Cada paso contiene `storage` y `pv`, incluso sin telemetría de ramas. Storage informa
`soc_before_kwh`, `soc_after_kwh`, `soc_before_percent`, `soc_after_percent`,
`capacity_kwh`, `reserve_kwh`, `requested_kw`, `applied_kw`, `observed_kw`,
`duration_hours`, eficiencias, pérdidas en reposo, estado y restricciones activas.
`requested_kw` puede ser null para dispositivos controlados por el modelo.
Positivo descarga, negativo carga. `observed_kw` corresponde a la solución del
intervalo; SOC final se lee después de la integración nativa de OpenDSS.
La consigna usa SolveSnap sin integración; solo `step` avanza energía. La respuesta
inmediata añade `soc_kwh`, `capacity_kwh`, `applied_kw`, `duration_hours: 0`.
Se rechaza control externo con StorageController/InvControl habilitado para evitar
consignas en conflicto; no se deshabilitan controles del modelo silenciosamente.

Fixture experimental reproducible: `tests/fixtures/reliability/transformer_storage.dss`.
No representa IEEE13 ni el alimentador de 1.396 clientes del manuscrito.

Las secciones siguientes conservan los ejemplos del contrato anterior; para campos
y capacidades ampliadas prevalece esta revisión.

Usar autenticación existente por cookie o Bearer. Las rutas pertenecen a una sesión y una ejecución interactiva. El propietario u operador puede enviar consignas y evaluar confiabilidad; un espectador puede leer resultados e historial. Se serializan las operaciones y se conserva afinidad al worker; el estado interactivo reside en memoria. OpenAPI describe los modelos vigentes.

## Telemetría QSTS

`POST /simulations/{session_id}/qsts/interactive/start`:

```json
{"duration_hours":1,"step_minutes":30,"profile_source":"constant","execution_mode":"manual","telemetry":true,"simulation_start":"2026-01-01T00:00:00-05:00"}
```

Avance con `POST .../qsts/interactive/step` y `{"run_id":"<uuid>","command_id":"<uuid>","expected_step":0}`. `result` incluye marcas UTC y local, duración, tiempo real de medición y `assets`: corrientes por fase del primer terminal, ampacidad normal, utilización, potencia y pérdidas por línea. El rating no disponible es `null`. `GET .../qsts/interactive/results?run_id=...&after_step=0` consulta resultados confirmados en memoria.

## Historial de estrés

`POST /simulations/{session_id}/thermal-history`:

```json
{"run_id":"00000000-0000-4000-8000-000000000001","asset_id":"Line.tail","horizon_hours":1,"lambda_base":0.2,"lambda_unit":"failures/mile/year","increment_per_overload_hour":0.1,"calibration_source":"ASSUMED fixture"}
```

Respuesta: `status`, `overload_hours`, `observed_hours`, `missing_rating_hours`, `lambda_base`, `lambda_adjusted`, unidad, fuente y motivo. El ajuste es `lambda_base * (1 + overload_hours * increment_per_overload_hour)` y requiere cobertura completa. Es una hipótesis de usuario, no una validación del manuscrito. Intervalos inválidos producen 422 y otro `run_id` 409.

## Confiabilidad nativa

`POST /simulations/{session_id}/reliability/evaluate`:

```json
{"run_id":"00000000-0000-4000-8000-000000000001","inputs":{"meter":"meter","expected_customers":10,"assume_restoration":false,"source":"ASSUMED fixture","assets":[{"element":"Line.head","fault_rate":0.1,"repair_hours":2,"permanent_percent":100},{"element":"Line.tail","fault_rate":0.2,"repair_hours":3,"permanent_percent":100}]}}
```

Respuesta verificada con fixture sintético:

```json
{"status":"ZONE_ONLY","source":"ASSUMED fixture","horizon":"annual","assume_restoration":false,"zone":{"meter":"meter","customers":10,"saidi_hours_per_customer_year":0.8,"saifi_interruptions_per_customer_year":0.3},"reason":null}
```

No se agregan medidores. Si faltan las comprobaciones mínimas se devuelve `MISSING_DATA` y `zone: null`. Las tasas y reparaciones temporales se restauran después de evaluar. Véase `LIMITACIONES.md` antes de usar un caso real.

## Storage

`POST /simulations/{session_id}/controls/storage/Storage.bess`:

```json
{"run_id":"00000000-0000-4000-8000-000000000001","command_id":"00000000-0000-4000-8000-000000000002","expected_step":0,"bus":"load","kw":20}
```

`kw` positivo descarga y negativo carga. Respuesta: `status` (`APPLIED`, `MISSING_DEVICE` o `NOT_SUPPORTED`), `requested_kw`, `observed_kw`, `soc_percent`, `state`, `converged` y `message`. El `command_id` repetido con el mismo contenido devuelve la respuesta previa; si cambia, o el paso está obsoleto, devuelve 409. La potencia observada es simulada y puede diferir de la solicitada.


## Estudios multirrecurso y anuales research/v1

Contrato aditivo: [ENGINE_RESEARCH_V1.md](../research/ENGINE_RESEARCH_V1.md).
Preflight, estado Storage, escenarios asíncronos, progreso/cancelación, series
paginadas y exposición/confiabilidad por activo conservan autorización y afinidad
al worker. Incluye separación entre ventana temporal y evaluación anual.

Revisión 2026-12-03: un context_conflict confirmado por el worker conserva HTTP 409 en ejecución pool; no se transforma en pérdida de contexto/503. Igual command_id e igual payload conserva idempotencia. Regresión local/pool en tests/test_research_studies.py y docs/validation/MANUAL_REVIEW_20261203.md.
