# Contrato de estudios research/v1

Prefijo público: `/simulations/{session_id}/research/v1`. Se mantiene autenticación,
propiedad y afinidad al worker. Viewer puede leer; owner/operator autorizado puede
iniciar/cancelar estudios. El RPC interno sigue requiriendo credencial de worker.

| Método | Ruta | Resultado |
| --- | --- | --- |
| GET | `/capabilities` | Límites y versión; native_resume=false. |
| GET | `/model/preflight` | Inventario, clientes, ramas, rating/tasas, protecciones, zonas y faltantes. |
| GET | `/storage/state` | Estado vivo del contexto de sesión; no avanza energía. |
| POST | `/reliability/scenarios` | StudySpec tipado; HTTP 202 y job_id. |
| GET | `/scenario-status/{job_id}` | Progreso, resultado o fallo explícito. |
| POST | `/scenario-status/{job_id}/cancel` | Cancelación cooperativa entre pasos. |
| GET | `/stress/annual/{job_id}` | Exposición/tasas/índices por activo y política. |
| GET | `/asset-series/{job_id}?asset_id=...&after_step=0&limit=96` | Página de intervalos nativos; máximo 1000. |

StudySpec incluye UUID command_id, scenario, config QSTS con fechas, plans por
Storage y todos sus kW (positivo descarga), stress_policy, límites de tensión
y thermal_traces opcionales. Un command_id repetido devuelve el mismo trabajo;
contenido distinto recibe 409. No se reintenta sobre otro worker. Máximo dos
estudios independientes admitidos por worker, 608 Storage y 17568 pasos por trabajo.
Cada escenario usa OpenDSSContextEngine/NewContext existente, timesteps secuenciales
y cierre explícito. No se introduce otro solucionador. El estudio largo corre fuera
del lock del contexto interactivo, manteniendo API disponible para otras sesiones.

Resultados y series comprimidas se guardan en SQLite por trabajo en el worker;
la respuesta final JSON incluye hashes, versiones, CPU de proceso, RSS y tiempo.
Las métricas CPU/RSS son de proceso y no aíslan un trabajo si hay concurrencia.
Los checkpoints son de evidencia, no snapshots nativos: tras caída se exige
reconciliación/reinicio; no se promete reanudación con controles/SOC conservados.
La sesión/API Manager continúa en memoria. Exportar resultados antes de borrar
volúmenes de worker; no se declara persistencia distribuida EFS de este directorio.

Solo un año calendario íntegro (8760/8784 h) permite aplicar ecuaciones anuales;
una ventana devuelve WINDOW_EXPOSURE_ONLY. La política predeterminada no calibra
tasas. Una sensibilidad con interpretación explícita conserva ASSUMED en resultados.
La ecuación 3 requiere series hot-spot y referencia con procedencia; sin ellas se
retiene tasa base y THERMAL_AGEING_NOT_EVALUATED. No hay temperatura ficticia.
COMPLETED describe ejecución; FULLY_FEASIBLE y VIOLATION_REMAINS distinguen factibilidad.

Preparación/reproducción sin despliegue:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_research_case
.\.venv\Scripts\python.exe -m scripts.run_research_evidence --hours 8760
.\.venv\Scripts\python.exe -m pytest tests -q -p no:faulthandler
```

La configuración de contenedores incluye el overlay research y los módulos de
contratos/core necesarios para API Manager. No se ejecutó build/deploy AWS.
