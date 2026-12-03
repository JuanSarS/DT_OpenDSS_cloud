# Auditoría del manuscrito original

Fuente principal: *Integrating DERMS Operational Data into Distribution System
Reliability Assessment*, Montenegro, Belchandan, Kerestes y Ramos. Trabajo
proporcionado por el usuario; publicación no confirmada. SHA-256 y parámetros en
`source_parameters.json`. Se inspeccionaron el XML OMML, ambas tablas, seis imágenes,
texto completo y bibliografía. Word exportó cinco páginas PDF sin editar el DOCX;
se inspeccionaron visualmente las cinco. El renderizador incluido carece de LibreOffice;
la exportación se hizo con Word instalado, en lectura y sin guardar el original.

## Ecuaciones verificadas

- Pág. 2, (1): `FAA = exp(15000/383.15 - 15000/(THS+273.15))`. Ambas fracciones
  están dentro del argumento exponencial en OMML. THS en °C; FAA adimensional.
- Pág. 2, (2): `FEQ = sum(FAA_i*t_i)/8760`. La sumatoria está en el numerador;
  `t_i` en horas. La implementación admite 8784 para calendario bisiesto, adaptación
  explícita; no atribuye esa modificación al manuscrito.
- Pág. 3, (3): `lambda_transformer_new = lambda_old * FEQ_new/FEQ_old`.
  Se exige referencia positiva, temperatura hot-spot y método/fuente explícitos.
  La figura 1 (pág. 2) es una tabla de temperaturas frente a carga/ambiente;
  no ofrece por sí sola parámetros dinámicos ni temperaturas anuales del alimentador.
  No se extrapola fuera de la tabla ni se inventa temperatura a partir de kVA.
- Pág. 3, (4): `lambda_line_new = lambda_0 + delta_lambda_overload*h_overload/8760`.
  El denominador no multiplica lambda_0. Tabla I (pág. 2) dice incremento "por hora",
  pero esa unidad no cierra sin interpretación con `h/8760`. Se requiere aclaración
  del autor. El código ofrece una sensibilidad explícita EQ4_ANNUAL_RATE_ASSUMPTION,
  tratando los rangos como tasas anuales equivalentes por milla; no es calibración.
  La predeterminada es NOT_CALIBRATED. La franja 0–10% no está publicada; solo
  se usa cota superior slight cuando se solicita expresamente. Critical es abierto
  "o mayor": el máximo de sensibilidad no es una cota física superior certificada.

IEEE C57.91-2025 se verificó en el catálogo oficial
<https://standards.ieee.org/ieee/C57.91/7163/>. Su texto íntegro no está disponible
localmente; no se atribuye conformidad térmica completa por haber implementado FAA.
Las temperaturas de ensayo analíticas prueban ecuaciones, no validan el equipo real.

## Tablas, figuras y referencias

Tabla I está en pág. 2; Tabla II en pág. 4 y permanece REFERENCE_ONLY. Figuras 2–5
en pág. 3 muestran topología, demanda, sobrecargas y evolución de tasa; figura 6
en pág. 4 compara cinco activos. Ninguna sustituye archivos DSS o perfiles brutos.
No se digitalizaron sus curvas para fingir una reproducción de 8760 observaciones.
La bibliografía completa está en pág. 5; no se redistribuye el DOCX ni sus figuras
en el paquete de publicación. El archivo JSON registra ecuaciones y datos de tablas.

Ref. [24] apunta a TYN_201 en SourceForge dssimpc. No se encontró localmente;
la página no pudo recuperarse y el endpoint SVN citado devolvió HTTP 404 el
3 de diciembre de 2026. No se presume correspondencia de otra revisión o licencia.
Se usa IEEE13 ya provisionado desde los ejemplos públicos OpenDSS. No se descargó
ni se sustituyó el modelo original. El overlay referencia sus archivos existentes;
antes de redistribuir el alimentador completo se debe confirmar su licencia upstream.

Ref. [25], EIA tabla 11.1: 2024 IEEE sin grandes eventos: SAIDI 131.6 min/año,
SAIFI 1.065/año y CAIDI 123.6 min/interrupción. Son estadísticas sistémicas,
no tiempos Repair por equipo. No se asignaron automáticamente a las líneas o
transformadores. Los Repair 3 h/5 h de la demostración son ASSUMED explícitos.

## Caso alternativo

`data/research/ieee13/manifest.json` declara PUBLIC_TEST_FEEDER_WITH_ASSUMPTIONS,
15 clientes experimentales, equivalente trifásico de reguladores, tres Storage,
PV, ratings y tasas supuestas. No es el caso de 1396 clientes, 608 baterías ni
la instalación situada a 1.56 km. El perfil anual es analítico y completo;
no representa observaciones del manuscrito. El importador valida checksums,
calendario y el validador DSS existente para futuros archivos originales.
