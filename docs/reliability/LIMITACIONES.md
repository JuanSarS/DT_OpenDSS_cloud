# Limitaciones actuales

## Actualización

La confiabilidad devuelve una zona con un medidor habilitado, todos los consumos en la zona, conteo declarado, entradas de todas las líneas y alguna protección habilitada; rechaza transformadores. No demuestra radialidad ni cobertura correcta de cada protección y carece de hash completo del modelo y versión del motor en respuesta. Es experimental para casos reales.

QSTS ofrece telemetría opcional de líneas, no transformadores ni tensión pu por activo; el calendario es una referencia suministrada por el cliente y no configura calendarios internos. El historial usa pasos confirmados en memoria y un ajuste lineal explícito, no un método del manuscrito. El usuario traslada la tasa ajustada a una nueva evaluación; faltan tres escenarios automáticos y envejecimiento térmico de transformadores.

Storage admite una consigna por paso con validación básica, pero faltan PV, plan 24 h, restricciones adicionales de SOC y pruebas de falla de worker. `APPLIED` confirma ejecución de la orden; revisar `converged` y `observed_kw`. Los datos de entrada y el circuito sintético no reproducen el manuscrito. Se localizaron el plan maestro y el manuscrito, pero no se verificaron archivos originales completos ni las tablas y unidades de calibración con una implementación reproducible. La sección inicial siguiente se conserva como estado histórico.

El componente de estrés no es un modelo térmico ni calcula SAIDI/SAIFI. La tasa se modifica únicamente para líneas con cobertura completa y una calibración explícita; transformadores y evidencia incompleta devuelven `NOT_EVALUATED`. La calibración debe validarse para el sistema y horizonte de estudio. No se ha conectado a sesiones, telemetría ni endpoints y no debe utilizarse como evidencia de replicación del manuscrito.

Faltan el cálculo nativo, verificación de zonas y protecciones, fixture DSS, telemetría, control DER y contrato API. La suite tiene fallos pendientes de diagnóstico. No se ha comprobado el comportamiento de despliegue ni la equivalencia eléctrica solicitada.
