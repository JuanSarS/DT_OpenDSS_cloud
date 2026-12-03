# Reproducción local

Desde la raíz en PowerShell, con Python y dependencias instaladas:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_reliability_native.py tests/test_thermal_history.py tests/test_interactive_qsts.py -q -p no:faulthandler
.\.venv\Scripts\python.exe -m pytest tests -q -p no:faulthandler
```

En Linux use el intérprete del entorno virtual, por ejemplo `.venv/bin/python`. El fixture `tests/fixtures/reliability/master.dss` usa parámetros sintéticos. Las pruebas HTTP usan ASGI y worker simulado local. En esta máquina el motor nativo necesitó ejecución fuera del aislamiento para la suite completa. No hay commits nuevos que revertir; si se hacen commits, revíselos y use un commit de reversión, sin descartar trabajo ajeno.
