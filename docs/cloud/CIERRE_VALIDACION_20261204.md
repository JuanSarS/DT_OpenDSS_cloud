# Cierre cloud de investigación — 4 de diciembre de 2026

Inicio local y referencia de imágenes AWS: f55c5827f4c3f95709a9711649f317f7076d3cd1, rama codex/motor-opendss-confiabilidad. Se conserva la rama. No se ejecutaron despliegues, escalados, destrucción, cambios IAM, push ni merge.

Se añadieron scripts/check_opendss_aws_readonly.py y su wrapper .ps1. Solo leen STS, stack, servicios, task definitions, tareas e imágenes ECR, además de health/OpenAPI. Comparan RunningCount contra DesiredCount, rollout y digests reales; no asumen tres workers. Requieren stack estable y contrato presente para PASS. No imprimen identidad AWS, secretos ni variables de contenedor. Un fallo devuelve evidencia BLOCKED y salida 2. El manifiesto del PC es referencia, no prueba aislada de ejecución ECS.

Estado observado: CREATE_COMPLETE, API 1/1 y workers 3/3. API task definition 13, worker 12; tags f55c582. Los digests activos coincidieron con ECR. Origen https://d25wustiq9433y.cloudfront.net. Evidencia sanitizada: evidence/aws_readonly_acceptance.json.

Desde DERMS se ejecutaron HTTPS autenticado, prueba nativa de una hora, B0 diario y B0/B1/B2. El job nativo fue 4d1d0eaf-a9c1-428d-8d83-26b4c12b671d. La cartera completa 27458866-681b-49d6-a5d6-84f9cef0840f tuvo 16 candidatos, 13 factibles, tres rechazados y 624 pasos. Los candidatos partieron de SOC equivalente; los índices nativos son anuales y usan tasas asumidas. DERMS no calculó física ni incorporó SAIDI/SAIFI a J.

Regresión: 111 pruebas aprobadas, sin omisiones, en 15.55 s. JUnit: evidence/motor_tests.xml. Una ejecución inicial restringida que no terminó se interrumpió solo en su árbol propio y se repitió con permisos locales normales; no se cuenta como PASS. Ruff del nuevo Python pasó. El análisis global conserva 121 incidencias históricas. No hubo cambios en ecuaciones, core, Dockerfiles ni infraestructura en este cierre.

Las guías, informe, matriz, SQL/RDF y Ollama real se describen en C:/Universidad/Maestria/DERMS_TKG_reliability/docs/cloud/. El anexo preserva los informes locales previos. Windows usa backend 8088, Vite 5173, Ollama 11434 y workers AWS. No se inició un motor local para los smokes cloud. Las sesiones propias terminaron y se cerraron; AWS siguió activo.

Permanecen las limitaciones: sin native resume garantizado, nuevo año AWS NOT_RUN y ausencia de calibración TYN_201/hot-spot. PV/flex no son actuados y la meta terminal solo está planificada. Cliente↔CloudFront usa TLS verificado; la plantilla conserva OriginProtocolPolicy=http-only hacia ALB. No se afirma TLS extremo a extremo del tránsito interno.

Git sigue secrets/aws/opendss-deployer_credentials.csv y secrets/aws/passwords.txt. No se leyeron ni copiaron valores. Si contienen material real, requieren rotación y saneamiento del historial antes de nuevas publicaciones. No se borraron ni se cambió IAM automáticamente.
