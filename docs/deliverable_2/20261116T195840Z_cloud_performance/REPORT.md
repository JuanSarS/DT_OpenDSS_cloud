# Evidencia Entregable 2 — rendimiento cloud

## Resultado de carga

| Campaña | Requests | Failures | RPS | p50 ms | p95 ms | p99 ms | max ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 5 usuarios | 1861 | 0 | 10.493283659010176 | 170 | 1100 | 1600 | 2678.275799997209 |
| 10 usuarios | 1889 | 1 | 10.525922859483687 | 320 | 2500 | 3200 | 4587.8206999987015 |

## Recursos workers

- CPU promedio de promedios: **52.038 %**
- CPU pico: **99.767 %**
- Memoria promedio de promedios: **31.519 %**
- Memoria pico: **83.398 %**

## Auto scaling

- Desired min: **1**
- Desired max: **4**
- Running min: **1**
- Running max: **3**
- Scale-out observado: **SI**

> Si `Scale-out observado` es NO, no declarar cumplida esa parte del Entregable 2: repetir la campaña con mayor duración/carga o un target CPU menor.
