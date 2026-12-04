# Evidencia Entregable 1 — Multi-contexto OpenDSS

Resultado global: **PASS**

Se comparó cada ejecución concurrente contra una referencia estrictamente secuencial,
excluyendo únicamente `session_id` y tiempos de ejecución del contenido comparable.

| Red | Secuencial exacto | 2 | 4 | 8 | 16 |
|---|---:|---:|---:|---:|---:|
| ieee13 | PASS | PASS | PASS | PASS | PASS |
| ieee34 | PASS | PASS | PASS | PASS | PASS |
| ieee123 | PASS | PASS | PASS | PASS | PASS |
| ieee8500 | PASS | PASS | PASS | PASS | PASS |
