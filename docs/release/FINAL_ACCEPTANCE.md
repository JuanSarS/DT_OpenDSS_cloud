# Aceptación final experimental — 2026-12-03

Rama codex/motor-opendss-confiabilidad. Inicio d8976f7dbbb61934e7b20f19b3e348b22a4db11e.
El commit final de código se obtiene con `git log -1 --format=%H`; el manifiesto
DERMS del paquete identifica exactamente la revisión del motor usada al empaquetar.
No push, merge ni AWS. Se preservaron evidencias D1/D2/D3 y modelos originales.

| Requisito | Estado | Evidencia y límite |
|---|---|---|
| Importación y datos explícitos | PASS | research.preflight, reliability.py y tests/test_research_studies.py; faltantes MISSING_MODEL_DATA con activo/campo/unidad |
| Líneas y transformadores nativos | PASS | inventario completo, flujos, utilización y DoReliabilityCalc; tests/test_reliability.py y test_research_studies.py |
| Storage físico múltiple | PASS | tres Storage en 48 pasos/24 h, continuidad SOC, contexto inicial aislado; tests previos reserva/capacidad/SolveSnap |
| Contrato y aislamiento worker | PASS | rutas autenticadas research/v1, RPC existente, dos estudios/contextos independientes, UUID y paginación; tests API |
| Perfil anual y escenarios | PASS | tres ejecuciones de 8760 pasos, 26280 convergentes; docs/research/evidence/annual_summary.json |
| Mitigación anual plenamente factible | FAIL | 2347/2293/2285 h de sobrecarga de cabecera; VIOLATION_REMAINS, no PASS físico |
| Fórmulas y unidades | PASS | FAA/FEQ/escala de tasa y conversión milla/km/ft; tests matemáticos y calendario bisiesto |
| Hot-spot de equipo real | BLOCKED | faltan trazas/modelo/parámetros originales; THERMAL_AGEING_NOT_EVALUATED; prueba analítica no valida transformador real |
| Sensibilidades Tabla I | PASS | sensitivity_summary.json: 9 evaluaciones nativas; ASSUMED_EQ4_SENSITIVITY, no calibración |
| Mejora de confiabilidad científicamente calibrada | BLOCKED | ambigüedad dimensional y ausencia de datos originales; diferencias numéricas no prueban beneficio real |
| Regresión Python | PASS | `.venv/Scripts/python.exe -m pytest tests -q -p no:faulthandler`: 111 passed, 1 warning, 13.54 s |
| Ruff código nuevo | PASS | contratos/core research, scripts research y test_research_studies.py; Ruff de entorno DERMS con configuración del motor |
| Ruff repositorio global | FAIL | 122 diagnósticos heredados, incluidos scripts de ejemplo upstream; no se ocultaron reglas ni modificaron fuentes externas |
| Demo HTTP y TKG | PASS | DERMS ejecuta tres procesos locales contra este worker/API: 16 candidatos; 13 completos/624 pasos y 3 rechazados |
| Recuperación nativa tras caída | NOT_RUN | reconciliación y reinicio explícito; no se implementa resume de contexto ni failover stateful |
| AWS/build de imágenes | NOT_RUN | Dockerfiles preparados; no build, despliegue ni medición cloud |
| Replicación de 1396 clientes | BLOCKED | PAPER_REFERENCE_NOT_REPLICATED; alternativa pública explícita de 15 clientes |

## Código y contratos

Nuevo: contracts/research.py; simulation_core/research.py y research_stress.py;
scripts build_research_case, import_research_manifest, audit_research_source,
run_research_evidence, replay_stress_sensitivity; tests/test_research_studies.py.
Modificado: unión de consultas/RPC, executor del worker, rutas interactivas API,
catálogo builtin, validación reliability y Dockerfiles API/worker. No se retiró
motor/funcionalidad histórica. Contratos: docs/reliability/ENGINE_CONTRACT.md y
docs/research/ENGINE_RESEARCH_V1.md. Inventario exacto: `git diff --stat d8976f7 HEAD`.

## Reproducción Windows

Desde este repositorio y con dependencias ya provisionadas:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_research_case
.\.venv\Scripts\python.exe -m scripts.run_research_evidence --hours 8760 --output data/runtime/reproduction_annual
.\.venv\Scripts\python.exe -m scripts.replay_stress_sensitivity data/runtime/reproduction_annual --output data/runtime/reproduction_sensitivity.json
.\.venv\Scripts\python.exe -m pytest tests -q -p no:faulthandler
```

El generador referencia data/networks/ieee13 ya provisionado, no descarga modelos.
Para originales: `python -m scripts.import_research_manifest RUTA/manifest.json`,
que verifica hashes/licencia declarada/calendario y validador DSS existente; luego
usar la importación autenticada del motor. No certifica correspondencia al artículo.

Rollback reversible, después de conservar nuevas ediciones: inspeccionar
`git log --oneline d8976f7..HEAD` y ejecutar `git revert --no-commit d8976f7..HEAD`,
revisar diff y crear commit de reversión. No ejecutado; nunca reset/clean/stash.
