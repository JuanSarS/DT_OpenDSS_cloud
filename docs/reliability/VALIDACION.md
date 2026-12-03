# Validación inicial

## Actualización de implementación

Regresión final: `.\.venv\Scripts\python.exe -m pytest tests -q -p no:faulthandler` → **101 passed, 1 warning in 10.22s**. Advertencia de Starlette sobre `httpx` y `TestClient`. Ejecución local fuera del aislamiento; no es evidencia de despliegue.

El árbol inicial tenía el mismo commit `661d325` y archivos rastreados sin cambios. Las 12 fallas de modelos se debían a que el código base llama `ntpath.isreserved`, inexistente en Python 3.12. Tras la compatibilidad conservadora: `pytest tests/test_custom_models.py -q -p no:faulthandler`: 12 passed.

Fixture OpenDSS real, datos ASSUMED: tasa de línea 0,2 → 0,5 produce SAIFI 0,3 → 0,6 interrupciones/(cliente·año) y SAIDI 0,8 → 1,7 horas/(cliente·año). `EnergyMeter.DoReliabilityCalc(False)` calcula los resultados. El fixture tiene dos líneas, fusible y 10 clientes. Los tests también comprueban restauración de tasa base, QSTS y Storage aislado (20 kW observado, SOC 80%, sin adelantar el reloj). El endpoint se verificó con executor local y remoto simulado. La suite completa tras el primer incremento produjo 95 passed y 1 warning; pruebas adicionales se ejecutaron por separado. La sección inicial siguiente se conserva como evidencia histórica, no como estado actual.

| Criterio | Resultado | Evidencia / limitación |
|---|---|---|
| Contabilidad de estrés independiente | PASS | `.venv\Scripts\python.exe -m pytest tests/test_thermal_history.py -q`: 7 passed. Datos sintéticos, sin OpenDSS. |
| Regresión general | FAIL | `.venv\Scripts\python.exe -m pytest tests -q`: 77 passed, 12 failed; las 12 fallas pertenecen a `test_custom_models.py`. La causa aún no se ha establecido. La salida incluyó excepciones nativas de Windows durante carga de DSS. |
| Cálculo nativo y fixture de confiabilidad | NOT_RUN | No implementado. |
| Telemetría temporal, DER y API nueva | NOT_RUN | No implementados. |
| Browser, Docker y AWS | NOT_RUN | Docker no permitió conexión al daemon; no se inició infraestructura ni se accedió a AWS. |

Una prueba aislada de archivo rechazado recibió HTTP 500 en vez de 400. Este dato no demuestra por sí solo si el fallo es del código, de versiones o del entorno. La suite se ejecutó con dependencias resueltas desde rangos, no con los lock de las imágenes.
