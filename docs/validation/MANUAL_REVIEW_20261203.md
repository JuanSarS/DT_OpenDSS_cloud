# Revisión manual local — 3 de diciembre de 2026

Inicio: codex/motor-opendss-confiabilidad, 8c9dfc6ae87544f8e9891930aca5a9d1623e3e7f. Se conservaron los datos y evidencias anteriores.

El ensayo HTTP con manager/worker independientes detectó que un rechazo confirmado context_conflict se traducía como InteractiveContextLost/503. remote_executor ahora conserva InteractiveConflict: mismo command_id y mismo contenido devuelve el job original; contenido distinto devuelve 409. tests/test_research_studies.py verifica ambas rutas, local y pool HTTP. No cambia el avance de Storage ni la afinidad del worker.

Pruebas finales: 111 passed, sin skips, en 14.196 s; JUnit manual_review_motor_tests.xml. Comando: .venv/Scripts/python.exe -m pytest tests -q -p no:faulthandler. Ruff select E4,E7,E9,F,I de los dos archivos modificados PASS. Ruff global: 121 hallazgos históricos, no se declara PASS global ni se modifica código de ejemplos ajenos para ocultarlos.

Se regeneró el overlay IEEE13 experimental sin cambiar hashes de Master.dss/annual_profile.csv. Se verificaron canónicos equivalentes de tres años/26280 pasos; NO se ejecutaron otra vez esos QSTS completos. replay_stress_sensitivity sí produjo nueve evaluaciones nativas, en data/runtime/review_sensitivity_20261203.json.

El laboratorio autenticado ejecutó 16 candidatos/13 factibles/3 rechazados, 624 intervalos, sobre contextos iniciales equivalentes. La comprobación manual añadió un job de dos pasos, Storage +10/-10 kW, lectura sin mutar la sesión base, faltantes precisos y conflicto409. Índices son anuales por zona; no SAIDI instantáneo. Los parámetros del overlay son asumidos y no reproducen TYN_201.

Informe integral, manual Windows, mapa de archivos/endpoints y pruebas sanitizadas:
C:/Universidad/Maestria/DERMS_TKG_reliability/docs/final_user_review/.
Ollama real se verificó desde DERMS con llama3.2:latest, SQL/RDF persistidos y 20 casos/15 inferencias reales. El motor sigue siendo la única autoridad física/de confiabilidad. No se enviaron documentos ni se ejecutaron AWS/push/merge.

Limitaciones: tasas sin calibración, hot-spot NOT_EVALUATED, mitigación anual aún con violaciones, recuperación física tras caída y AWS NOT_RUN. La guía distingue cada comprobación de las no ejecutadas. Usar nuevos directorios para repetir sin sobrescribir historia.
