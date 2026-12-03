# Plan maestro de evolución del prototipo DERMS–TKG

**Versión de planeación:** 1.0 · **Fecha:** 2 de diciembre de 2026  
**Alcance:** propuesta de arquitectura, metodología y plan de ejecución. **No** constituye un parche, una validación del despliegue en AWS ni un prompt de Codex.

## 1. Propósito y pregunta orientadora

Desarrollar una **plataforma experimental de simulación, optimización y explicación** para redes de distribución, que integre el motor OpenDSS Cloud, la toma de decisiones DERMS, un **único sistema lógico de conocimiento RDF/CIM con estados temporales** y un asistente Ollama basado en recuperación de evidencias. La plataforma debe cuantificar cómo las decisiones sobre BESS y otros DER modifican las sobrecargas, las tasas de falla esperadas y los indicadores **SAIDI** y **SAIFI**, bajo hipótesis y datos reproducibles.

**Pregunta de trabajo:** ¿cómo incorporar el estado operativo de la red y el conocimiento temporal en las decisiones de un DERMS, y evaluar mediante OpenDSS su efecto proyectado sobre SAIDI y SAIFI?

La contribución principal es la **plataforma y el método trazable de extremo a extremo**, no una competición aislada entre motores SQL y RDF. Se conservarán controles y escenarios de referencia para demostrar validez y reproducibilidad.

## 2. Fuentes y delimitación de lo que respaldan

1. **Repositorio DERMS_TKG**, `https://github.com/JuanSarS/DERMS_TKG`: aplicación FastAPI/Vite, prototipo MILP energía, RDF/CIM, consultas temporales, Ollama, histórico y interfaz. El README de `master` aún describe el despacho energético originalmente desacoplado; no debe presumirse que `master` coincide con las ramas del acoplamiento.
2. **Repositorio DT_OpenDSS_cloud**, rama `codex/fix-collaboration-custom-models`, `https://github.com/JuanSarS/DT_OpenDSS_cloud/tree/codex/fix-collaboration-custom-models`: motor AltDSS/OpenDSS, QSTS, avance interactivo, operaciones de interruptores, sesiones aisladas, API y workers. El archivo comprobado `packages/simulation_core/engine.py` expone `begin_qsts`, `advance_qsts`, `advance_interactive` y `operate_switch`; **no se ha identificado ahí un procedimiento de cálculo de SAIDI/SAIFI**.
3. **Montenegro, Belchandan, Kerestes y Ramos**, *Integrating DERMS Operational Data into Distribution System Reliability Assessment*, manuscrito facilitado `Quantifying_DERMS_performance_v0.docx`. Presenta la cadena sobrecarga → envejecimiento/tasa de falla → confiabilidad y escenarios BESS; no aporta en el documento un conjunto completo de archivos fuente reutilizables. Debe citarse como **manuscrito proporcionado** hasta confirmar una publicación.
4. **Noreña y Perez (2026)**, *Performance Evaluation of a Cloud-Native Open-Source Power System Digital Twin for Real-Time Simulation*, *Energies*, 19(8), 1982. DOI: `10.3390/en19081982`. Evalúa DPsim/VILLAS y varias infraestructuras para simulación en nube. **No es una metodología de confiabilidad DERMS/SAIDI**; sirve como referencia para medidas de latencia, despliegue y reproducibilidad.
5. **EPRI, OpenDSS**: interfaz `EnergyMeter.DoReliabilityCalc`, `Meters.SAIDI`, `Meters.SAIFI`, tasas de falla de elementos, conteo de usuarios y zonas de protección. Requiere una red y parámetros de confiabilidad correctamente preparados.

## 3. Decisiones de arquitectura

- **Dos repositorios, responsabilidades inequívocas**:
  - **Motor OpenDSS Cloud:** compilación de modelos, estados por intervalo, flujos de potencia, telemetría por activo, identificación de sobrecargas, servicios nativos de confiabilidad, simulación interactiva y aplicación segura de consignas.
  - **DERMS_TKG:** importación/validación de datos, escenarios, optimizador, cálculo de objetivos y evaluación de candidatos, grafo unificado, Ollama, interfaz, auditoría y reportes.
- **Un solo grafo de conocimiento lógico**: RDF `Dataset` o almacén equivalente con identificadores estables de activos, decisiones, estados y resultados; utilizar **grafos nombrados** para vistas de topología, operaciones, decisiones, evaluaciones y procedencia, sin perder la unicidad de las entidades. No confundir un grafo lógico con un único archivo `.ttl` obligatorio.
- **OpenDSS es el árbitro de factibilidad eléctrica**: prohibido declarar “validación BESS” cuando solo se varía `LoadMult`. La ruta de proxy queda como legado claramente etiquetado, no como modo de investigación principal.
- **Ollama no optimiza ni controla la red**: su función es interpretar evidencia recuperada por consultas estructuradas. No se requiere fine-tuning.
- **Lo interactivo no equivale automáticamente a tiempo real**: el tiempo simulado y la latencia de ejecución se muestran por separado.

## 4. Modelo de datos y casos de estudio

### 4.1. Alimentadores

- **IEEE13:** conjunto mínimo de aceptación funcional para comprobar contratos, telemetría, modelado eléctrico y grafo. No adjudicarle arbitrariamente los 1.396 clientes del manuscrito.
- **Alimentador de confiabilidad:** recuperar, revisar licencias y reproducibilidad del **Urban distribution feeder example 201 (TYN_201)** citado en el manuscrito, o seleccionar un alimentador alternativo con topología, zonas, protección, cargas y clientes suficientemente documentados.
- Mantener referencias entre **IDs OpenDSS ↔ IDs CIM ↔ URI RDF**, con validaciones de unicidad y correspondencia explícitas.

### 4.2. Datos imprescindibles

- Archivo DSS del alimentador, ratings de líneas y transformadores, contadores `EnergyMeter`, fusibles/reconectadores/seccionadores, clientes por carga o sección, tasas de falla base y tiempo de reparación.
- Perfiles de demanda y FV con fecha/hora, zona horaria, unidad, resolución temporal y procedencia. Los perfiles Ausgrid actuales solo sirven como datos de demostración y **no representan por sí solos el alimentador del manuscrito**.
- Parámetros de BESS por activo: ubicación, potencia (kW), energía (kWh), eficiencia, límites SOC, disponibilidad, control y regla de operación.
- Variables térmicas necesarias para modelos de envejecimiento de transformadores, en particular temperatura ambiente y parámetros térmicos o hipótesis documentadas.
- **Clasificar cada dato** como MEDIDO/HISTÓRICO, REFERENCIA, SIMULADO, DERIVADO o SUPUESTO; adjuntar fuente, método y versión.

### 4.3. Referencia del manuscrito

Sistema de **1.396 clientes**, demanda de punta de **9,9 MW** durante febrero, **60 fusibles y 1 reconectador**; se estudia un año y se registran sobrecargas en 24 líneas aéreas y en un transformador de subestación. Analiza **608 BESS residenciales de 13 kWh** con reserva SOC mínima 20%, además de un BESS centralizado de **6 MW/18 MWh**. Estos parámetros describen el **caso publicado en el manuscrito** y solo pasarán a ser entradas reales del prototipo si se dispone del modelo y datos compatibles.

Los valores de referencia SAIFI / SAIDI son:

| Caso | SAIFI (interrupciones/cliente·año) | SAIDI (h/cliente·año) |
| --- | ---: | ---: |
| Base | 0.20660 | 2.00474 |
| Sobrecargas incluidas | 0.22030 | 2.13758 |
| DERMS con BESS residenciales | 0.21666 | 2.10159 |
| DERMS con BESS centralizado | 0.21426 | 2.07832 |

**No presentarlos como resultados propios** ni exigir coincidencia numérica sin disponer de los mismos perfiles, tasas, reparación, protección y modelo.

## 5. Metodología de confiabilidad

### 5.1. Simulación temporal y estrés térmico

Para cada instante simulado `t` y activo eléctrico `a`, OpenDSS devuelve o permite calcular su corriente/potencia y capacidad nominal. Se define, por ejemplo, el índice adimensional de carga:

\[
L_{a,t}=\frac{I_{a,t}}{I_{a,\mathrm{nom}}}
\]

La sobrecarga se detecta cuando `L > 1`. Para transformadores puede ser más adecuado un índice de carga basado en kVA y modelo térmico específico. Por intervalo se conserva `timestamp_inicio`, `timestamp_fin`, `duración_h`, corriente/potencia, rating, sobrecarga, convergencia y URI del activo.

El cálculo de envejecimiento y falla es **por activo**, no sobre una única potencia total de alimentador. El manuscrito utiliza rangos de tasas incrementales por hora de sobrecarga para líneas y un factor de aceleración de envejecimiento para transformadores. El modelo debe mantener **consistencia dimensional** al integrar esas tasas.

### 5.2. Tasas de falla ajustadas

Como expresión de diseño, sujeta a la definición exacta de las unidades y parámetros del manuscrito:

\[
\lambda_{a,\mathrm{ajustada}}^{(\mathrm{año})} =
\lambda_{a,0}^{(\mathrm{año})} +
\sum_t g_a(L_{a,t},\,\mathrm{temperatura},\,\mathrm{clase})\,\Delta t_h
\]

Para líneas, `g` se selecciona según magnitud y duración de sobrecarga, con tablas o curvas documentadas. Para transformadores, derivar el factor de envejecimiento térmico apropiado antes de actualizar la falla esperada. **No aplicar una misma fórmula universal a todas las tecnologías de activos**.

### 5.3. SAIFI / SAIDI con OpenDSS

La interfaz nativa de OpenDSS dispone de `EnergyMeter.DoReliabilityCalc(AssumeRestoration)`, `SAIFI` y `SAIDI`. Exige comprobar zonas de medida, número de clientes, tasas de falla, tiempos de reparación, porcentaje de fallas permanentes y elementos de protección.

Definiciones conceptuales:

\[
\mathrm{SAIFI}=\frac{\sum_a \lambda_a N_{a,\mathrm{interrumpidos}}}{N_{\mathrm{total}}}
\quad [\mathrm{interrupciones/(cliente\,año)}]
\]
\[
\mathrm{SAIDI}=\frac{\sum_a\lambda_aN_{a,\mathrm{interrumpidos}}r_{a,\mathrm{efectivo}}}{N_{\mathrm{total}}}
\quad [\mathrm{h/(cliente\,año)}]
\]

Son **índices esperados de confiabilidad asociados a un horizonte anual**; no números instantáneos que deban etiquetarse como “SAIDI del minuto 30”. Durante una simulación manual sí puede actualizarse el historial de estrés y la contribución acumulada de riesgo, y ejecutar un **nuevo escenario estimado de SAIDI/SAIFI** en puntos de evaluación explícitos. Un QSTS convergente no cuenta como prueba automática de continuidad de servicio.

## 6. Nueva formulación de optimización

### 6.1. Objetivo de alto nivel

\[
\min_{u} J_R(u)=
  w_D\frac{\widehat{SAIDI}(u)}{SAIDI_{\rm ref}} +
  w_F\frac{\widehat{SAIFI}(u)}{SAIFI_{\rm ref}} +
  w_C\frac{C_{\rm operación}(u)}{C_{\rm ref}} +
  w_B\frac{E_{\rm usoBESS}(u)}{E_{\rm ref}}
\]

`u` comprende consignas BESS/FV/carga flexible y, **solo si se modelan y autorizan explícitamente**, algunas decisiones de reconfiguración. Las ponderaciones son configurables, no valores inventados de la literatura. Los denominadores son referencias positivas, validadas y versionadas; si son cero debe usarse otra normalización documentada. El costo operativo será secundario frente a la confiabilidad; las tensiones y sobrecargas críticas deben respetarse mediante restricciones y no solo penalizaciones.

**Advertencia matemática:** `SAIDI(u)` y `SAIFI(u)` no son funciones lineales simples de 48 potencias BESS. Provienen de QSTS, daño térmico, tasas de falla, topología y cálculo de confiabilidad. No prometer resolver este problema complejo con un único MILP sin aproximaciones.

### 6.2. Algoritmo pragmático de dos niveles

1. **Nivel interno:** optimizador MILP o equivalente propone consignas con restricciones SOC, potencia, energía, disponibilidad TKG y aproximaciones calibradas de límites térmicos/voltaje.
2. **Nivel externo:** motor OpenDSS aplica consignas reales en `Storage`/`PVSystem` y evalúa QSTS, pérdidas, sobrecargas y tensiones; transforma el estrés en tasas de falla, ejecuta confiabilidad y devuelve SAIDI/SAIFI estimados.
3. **Realimentación:** rechaza candidatos no factibles; actualiza restricciones/cortes, sensibilidad o reglas de búsqueda y prueba otra alternativa, respetando un presupuesto de evaluaciones. Acepta el mejor candidato factible y guarda tanto la mejora como su coste computacional.

La interfaz indicará explícitamente si el valor de J es **estimado/surrogado** o **recalculado con OpenDSS**. La posibilidad de optimizar directamente un objetivo de confiabilidad bajo el motor deberá verificarse en hitos experimentales.

## 7. Motor OpenDSS Cloud: cambios previstos

El archivo `packages/simulation_core/engine.py` de la rama revisada tiene `begin_qsts`, `advance_qsts`, `advance_interactive`, `operate_switch` y `branch_catalog`. **No se encontró allí un cálculo de confiabilidad integrado**. Hay que diseñar y probar las siguientes extensiones **antes de fijar rutas públicas definitivas**:

1. **Telemetría por activo y tiempo:** corrientes de línea, utilización de ampacidad, carga de transformador, tensiones, pérdidas, estado del Storage, carga/descarga, SOC y estado de protección; marcar valores no soportados o no disponibles.
2. **Servicio de confiabilidad:** preparar/validar `EnergyMeter`, `NumCust`, `FaultRate`, tiempos de reparación y protección; aplicar escenarios de tasas de falla y ejecutar `DoReliabilityCalc`; devolver resultados por zona y agregado del sistema, con unidades y procedencia.
3. **Modo interactivo gobernado:** inicializar sesión persistente, obtener estado, avanzar exactamente un intervalo simulado, consultar resultados, eventualmente proponer/aplicar consignas en modelos con dispositivos reales; mantener aislamiento por sesión/worker.
4. **Comandos seguros tipados:** no aceptar texto DSS arbitrario por WebSocket; añadir capacidades tipadas para activos permitidos, límites, autenticación/autorización y trazas. El navegador no controla libremente el motor.
5. **Separación de estado temporal y confiabilidad anual:** acumulación de estrés a cada intervalo; actualización de falla y SAIDI/SAIFI en hitos explícitos, no cálculo ficticio de SAIFI cada 30 minutos.
6. **Contratos y despliegue:** versionado compatible; comprobar que los modelos personalizados se comparten realmente entre API y workers del entorno desplegado; no romper QSTS ni el modo de observador/colaboración.

**Propuesta de capacidad**, no afirmación de endpoints ya existentes: acciones API para `reliability/evaluate`, `scenario/thermal-assets`, `interactive/advance` y `der/setpoints`, diseñadas tras auditar el contrato que ya está desplegado.

## 8. DERMS_TKG: cambios previstos

- Reemplazar el objetivo económico original **como objetivo principal**, conservando energía, degradación de batería, recorte FV, pérdidas y tensiones como métricas/restricciones secundarias.
- Organizar el cálculo de J, normalización, parámetros, restricciones y evaluaciones del motor en **módulos cohesionados y limitados**, no dispersar reglas matemáticas por la interfaz.
- Crear una máquina de estados de corrida: `CREATED → BASELINE_QSTS → RELIABILITY_BASELINE → TKG_CONTEXT_READY → OPTIMIZING → DISPATCH_QSTS → RELIABILITY_EVALUATED → COMPLETED` o `FAILED/PARTIAL`, con fallas trazables.
- Incorporar la curva de sobrecarga por activo y el cálculo de envejecimiento/tasas de falla, conservando la fuente de cada parámetro.
- Consumir consigna individual real (no proxy LoadMult) al comprobar operación BESS, solo cuando el motor permita la actuación y telemetría necesarias.
- Exponer selección de escenario anual, ventana de optimización y resolución temporal (por ejemplo, año horario para estrés y ventana diaria para despacho), con alineación horaria explícita.
- Utilizar un **mismo dataset de conocimiento** para topología, configuraciones, estados temporales, restricciones, decisiones, simulaciones y evidencias.
- Mejorar Ollama para consulta bajo demanda vía SPARQL/SQL con herramientas de solo lectura, recuperación por URI de activo y timestamp, citas de evidencia, y respuesta `NO_DATA` si falta validación.

## 9. Un grafo lógico con múltiples estados

**Modelo recomendado:** un dataset RDF con **grafos nombrados** que permitan seleccionar vistas sin duplicar la identidad de cada activo:

- `network/reference`: red CIM y correspondencia con dispositivos OpenDSS.
- `network/state/{run}/{period}`: tensiones, cargas, temperatura/estrés, interruptores, fallas, indisponibilidad, estado BESS y vigencia temporal.
- `decision/{run}`: propuestas DERMS, variables, restricciones utilizadas, aceptación/rechazo.
- `reliability/{run}`: parámetros de falla, reparaciones, zonas de clientes, SAIDI/SAIFI y horizonte asociado.
- `provenance/{run}`: datos de origen, comandos y versión del motor, modelos, hashes, tiempo de registro y validación.

**Relaciones esenciales:** `hasStateAt`, `validFrom`, `validTo`, `recordedAt`, `usedKnowledge`, `proposedAction`, `evaluatedBy`, `affectedAsset`, `hasReliabilityAssessment`, `sourceKind`. Conservar observaciones como `SIMULATED`, `DERIVED`, `REFERENCE`, `MEASURED`, `ASSUMED` sin mezclarlas.

Los activos usan URIs estables; un nuevo estado **no crea otro activo**. RDFLib para construcción y consultas; evaluar Oxigraph para persistencia según volumen. La base SQL puede mantenerse para eficiencia en telemetría y corridas; **no se considera un segundo grafo**.

Se debe comprobar que un evento temporal del TKG efectivamente cambie las restricciones del optimizador, que el motor valide la nueva decisión y que la evaluación de confiabilidad se enlace mediante sus URIs.

## 10. Ollama: función definitiva

- Motor preentrenado local (modelo configurado y verificable); **sin fine-tuning previsto**.
- El backend recibe una pregunta sobre activos, fechas y escenarios, emite consultas acotadas a RDF/SQL y construye un paquete compacto de hechos con `run_id`, `asset_uri`, `timestamp`, unidades, fuentes y calidad.
- El LLM explica el mecanismo: estado → sobrecarga → cambio de tasa de falla → SAIDI/SAIFI estimados → decisión DERMS → estado posterior. No debe atribuir relaciones causales no demostradas al TKG.
- Respuestas con referencias de aserciones y avisos `ESTIMATED`, `SIMULATED`, `NOT_VALIDATED`, `NO_DATA`; nunca inventar mediciones.
- Pruebas automáticas de preguntas con respuestas verificables y prohibición de acciones de control por texto del LLM.

## 11. Interfaz: tiempo, unidades y explicabilidad

- **Eliminar `Paso 1 / Paso 2` como rótulo principal**; usar fecha/hora en zona definida, duración de intervalo y etiqueta de “tiempo simulado” (internamente pueden existir índices).
- **Gráficas** con ejes, leyendas y unidades: potencia kW/MW, energía kWh/MWh, corriente A, utilización térmica %, tensión pu, SOC %, pérdidas kW, falla esperada fallas/año, SAIFI interrupciones/(cliente·año), SAIDI h/(cliente·año), tiempo de solución ms/s.
- **Panel de escenarios**: referencia, propuesta DERMS, resultados validados y estado de factibilidad; compararlos por el mismo horizonte y mismos parámetros de confiabilidad.
- **Vista temporal**: sobrecargas por activo y hora, disponibilidad, decisiones y violaciones, con cursores sincronizados.
- **Vista de confiabilidad**: indicadores por zona y red, contribuciones por activo, incrementos de tasa de falla y advertencias de extrapolación.
- **Explorador TKG**: una sola entidad de activo con selección de instante/versión y enlaces hacia estado, restricción, decisión y resultado OpenDSS.
- **Panel LLM**: respuesta breve + evidencias expandibles, sin volcar JSON en bruto como respuesta final.
- **Modo interactivo**: avanzar a la siguiente hora/intervalo simulado y ver su telemetría; presentar tiempos simulados y tiempos de ejecución como magnitudes distintas.

## 12. Secuencia de desarrollo por fases y entregables

| Fase | Repositorio prioritario | Entregable y puerta de aceptación |
|---|---|---|
| **F0 · Auditoría y datos** | Ambos | Inventario de capacidades y endpoints existentes, ramas/commits, modelos y compatibilidad; inventario del alimentador de confiabilidad; matriz de parámetros con procedencia. **No avanzar si faltan usuarios, protección, ratings o datos mínimos.** |
| **F1 · Confiabilidad mínima verificable** | Motor | Caso de prueba reproducible de `DoReliabilityCalc`, `SAIDI` y `SAIFI` con usuarios y tasas documentadas; pruebas de equivalencia con cálculo local de referencia y no regresión QSTS. |
| **F2 · QSTS térmico e interactivo** | Motor | Telemetría de líneas y transformadores por timestamp; sobrecargas y estados interactivos persistentes; avance manual de intervalo sin falsear tiempo real ni modificar el circuito original. |
| **F3 · Metodología del manuscrito** | Motor + DERMS | Una ejecución anual o equivalente claramente parametrizada: estrés → envejecimiento → tasas de falla → SAIDI/SAIFI; caso de referencia con cálculos trazables. |
| **F4 · DERMS optimiza confiabilidad** | DERMS | Objetivo J_R normalizado; candidato BESS/FV, QSTS y evaluación de confiabilidad por candidato; rechazo de violaciones, auditoría de iteraciones, mejora calculada respecto a referencia. |
| **F5 · Unificación RDF/TKG** | DERMS | Un dataset lógico con URIs estables, estados históricos, conocimiento consultado antes de optimizar y evaluación vinculada; consultas `as-of` sin filtración temporal. |
| **F6 · Ollama + interfaz** | DERMS | Explicación con evidencias URI, gráficas con unidades, tiempo real de escenario, tablas de activos/índices/violaciones, resumen y exportación por corrida. |
| **F7 · Validación de prototipo** | Ambos | Prueba completa end-to-end, escenarios de referencia y control, sensibilidad a parámetros, calidad de fuente, reproductibilidad, documentación científica y desempeño cloud. |

Las fases **F1–F3 son bloqueantes para declarar confiabilidad implementada**. El desarrollo del TKG y la UI puede avanzar en paralelo, pero ninguna vista debe etiquetar métricas simuladas como verificadas si la capa de motor está pendiente.

## 13. Ensayos y criterios de aceptación

1. **Contrato funcional:** con el mismo circuito, parámetros y semilla, la corrida baseline reproduce los mismos resultados y `DoReliabilityCalc` retorna valores coherentes por zona con `EnergyMeter` definido.
2. **Conservación:** el motor sigue ejecutando snapshot, QSTS e interacción anteriores; trabajadores aislados no comparten estado accidental.
3. **Integridad eléctrica:** las decisiones BESS se aplican al circuito como dispositivos/modelos explícitos; OpenDSS confirma telemetría individual, balances y restricciones, o declara `NOT_SUPPORTED`.
4. **Año vs ventana:** SAIDI/SAIFI siempre reportan el horizonte anual o equivalente explícito; 24 horas no se presentan sin más como SAIDI/SAIFI anuales medidos.
5. **Riesgo consistente:** se conservan índices baseline, índices después de sobrecargas e índices después del DERMS, con hipótesis de falla y reparación invariantes salvo cambios explícitos.
6. **Optimización verificable:** cada J_R se asocia al mismo candidato y sus resultados OpenDSS; candidatos violadores no aparecen como soluciones óptimas aceptadas.
7. **TKG real:** introducir un evento de indisponibilidad cambia la restricción del MILP y la decisión; sin evento, se mantiene el caso control. Las aserciones tienen vigencia temporal, origen y URI estable.
8. **Ollama trazable:** no inventa métricas; devuelve fuentes exactas y estados de calidad; la ausencia de datos produce un aviso.
9. **Interfaz coherente:** todas las gráficas y tablas expresan unidades, marcas de tiempo y tipos de resultados (REAL/REFERENCE/SIMULATED/DERIVED/ASSUMED).
10. **Calidad automatizada:** Python/pytest, Ruff, frontend npm/Vite/Biome, pruebas de API y contratos, emulación de fallos de CloudFront, pruebas de concurrencia y exportaciones deterministas.
11. **Método reproducible:** guardar commit de cada repo, versión motor, hash del DSS/datos, parámetros y pesos, URI de grafo, zona de medida, temporalidad y resultados por cada corrida.

## 14. Riesgos técnicos que deben resolverse

- **El IEEE13 estándar puede no disponer de los clientes, protecciones y datos de falla necesarios** para calcular una confiabilidad representativa de 1.396 usuarios. Utilizarlo solo para aceptación mínima y seleccionar un circuito de confiabilidad adecuado.
- **El manuscrito adjunto no incluye la base de datos anual ni todos los modelos de activos**; su tabla de resultados es una referencia de metodología y magnitud, no una fuente para rellenar huecos con valores inventados.
- **Las tasas de falla, las temperaturas y las reglas de protección condicionan SAIDI/SAIFI**; no deducirlos únicamente de `total_kw` y `min_voltage_pu`.
- **Función J_R compuesta no lineal:** se debe diferenciar objetivo formal, aproximación MILP y evaluación real del motor.
- **Dependencia entre QSTS y confiabilidad:** modelar el envejecimiento acumulado sin confundirlo con interrupciones observadas por el simulador.
- **Operación interactiva vs real-time cloud:** no atribuir determinismo duro al modo manual. El artículo MDPI aborda DPsim/VILLAS, no prueba los tiempos del motor de este proyecto.
- **Un grafo lógico no significa guardar todo en memoria:** la política de persistencia, volumen y versión debe medirse.
- **Privilegios y seguridad:** aplicaciones cliente no editan el DSS desplegado arbitrariamente; trabajo en ramas, contratos versionados, smoke tests y rollback.

## 15. Alcance inicial definitivo (MVP científico ampliado)

**Incluir:** un alimentador documentado con clientes y protección; un año/período explícito para sobrecargas y estimación de confiabilidad; BESS bajo control por ventana de despacho; QSTS inicial, optimización con TKG, nuevo QSTS aplicado realmente, actualización de falla y SAIDI/SAIFI, registro único temporal y explicación Ollama; ejecución interactiva y visualizaciones con unidades.

**No prometer en la primera entrega:** restauración real por microred/islanding, pronóstico de fallas con ML entrenado, cálculo instantáneo de SAIFI, optimización global exacta y garantía de reducción de SAIDI/SAIFI, operación física automática, reproducción numérica exacta de la tabla del manuscrito sin datos originales, validación de tiempo real duro o fines operativos industriales.

## 16. Próximo movimiento tras aprobar este plan

Preparar **dos prompts Codex separados y coordinados** (primero motor OpenDSS, luego DERMS_TKG) con contratos exactos, archivos afectados, pruebas y criterios de aceptación, una vez hecha **F0 auditoría de ramas y endpoints**. No editar la infraestructura ni desplegar por defecto durante la fase de generación de código. Cada PR deberá incluir diagnóstico del estado anterior, pruebas locales, limitaciones y una operación de rollback.

### Referencias primarias

- Montenegro, D., Belchandan, R., Kerestes, R. y Ramos, G. *Integrating DERMS Operational Data into Distribution System Reliability Assessment*. Manuscrito de trabajo adjunto, versión `Quantifying_DERMS_performance_v0.docx`, fecha de publicación no confirmada.
- Noreña, J.-P. y Perez, E. (2026). *Performance Evaluation of a Cloud-Native Open-Source Power System Digital Twin for Real-Time Simulation*. *Energies*, 19(8), 1982. https://doi.org/10.3390/en19081982
- EPRI. *OpenDSS Documentation*: https://opendss.epri.com/DoReliabilityCalc.html ; https://opendss.epri.com/SAIFI.html ; https://opendss.epri.com/SAIDI.html ; https://opendss.epri.com/FaultRate.html
- DSS-Extensions. *DSS-Python IMeters API*: https://dss-extensions.org/DSS-Python/apidocs/dss/dss.IMeters.html
- Repositorios: https://github.com/JuanSarS/DERMS_TKG y https://github.com/JuanSarS/DT_OpenDSS_cloud/tree/codex/fix-collaboration-custom-models
