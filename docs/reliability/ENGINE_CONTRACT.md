# Contrato experimental para DERMS_TKG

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
