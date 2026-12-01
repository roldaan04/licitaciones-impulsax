# Reto Impulsax — Licitaciones TI del 24/11/2026

## Objetivo
Sacar TODAS las licitaciones publicadas el **24 de noviembre de 2026** en España relacionadas con
**desarrollo web, software e inteligencia artificial**, con importe **inferior a 70.000 €**, y extraer
de sus pliegos (PCAP/PPT) cuatro bloques de información. El resultado se comparará con la lista real
de ese día: la exhaustividad (no dejarse ninguna) y la exactitud (no inventar datos) son lo que cuenta.

## Fuentes (solo datos abiertos oficiales)
- PLACSP, sindicación 643 (perfiles alojados en la Plataforma):
  `https://contrataciondelsectorpublico.gob.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom`
- PLACSP, sindicación 1044 (plataformas autonómicas agregadas). Verifica la URL exacta del feed
  en la página de datos abiertos de PLACSP antes de usarla.
- NO hacer scraping de la interfaz web (JSF) de PLACSP: todo sale del XML CODICE de los feeds y de
  las URLs de documentos que vienen dentro.
- Contratos menores (sindicación 1143): FUERA del alcance (no son licitaciones abiertas). Dejarlo
  anotado en DECISIONES.md.

## Datos técnicos ya conocidos
- El ZIP mensual pesa cientos de MB y el servidor NO admite reanudar descargas: no usarlo.
- Estrategia: descargar el .atom principal y seguir `<link rel="next">` hacia atrás. Nombres tipo
  `licitacionesPerfilesContratanteCompleto3_AAAAMMDD_HHMMSS_N.atom`, ~15 MB y ~500 entradas cada uno,
  5-6 por día. Parar cuando se hayan cubierto los archivos del 24 y del 25/11 (lo publicado a última
  hora del 24 puede ir en el lote del 25). No procesar el mes entero.
- Las conexiones se cortan a veces: timeouts largos, reintentos, y cachear en `data/raw/` todo lo
  descargado (si el archivo ya existe, no volver a bajarlo).
- Una misma licitación reaparece en varios archivos cuando se actualiza: deduplicar por
  `ContractFolderID` + órgano, quedándose con la entrada más reciente, pero tomando la fecha de
  publicación del anuncio de licitación (`ValidNoticeInfo` → `IssueDate`), no `<updated>`.

## Campos CODICE a extraer de cada entrada
expediente (`ContractFolderID`), órgano (`LocatedContractingParty/Party/PartyName/Name`),
título (`ProcurementProject/Name`), importes (`BudgetAmount`: TaxExclusiveAmount, TotalAmount,
EstimatedOverallContractAmount), CPV (`RequiredCommodityClassification/ItemClassificationCode`),
estado (`ContractFolderStatusCode`), fin de plazo (`TenderSubmissionDeadlinePeriod`), tipo de
procedimiento, lotes, URL del PCAP (`LegalDocumentReference`), URL del PPT
(`TechnicalDocumentReference`), enlace directo (`<link>` de la entrada).

## Criterios de filtro (cada decisión, apuntada en DECISIONES.md)
1. **Fecha**: anuncio de licitación publicado el 24/11/2026.
2. **Temática**: CPV 72* (servicios TI) o 48* (software), y además palabras clave en el título
   (web, portal, software, aplicación, app, plataforma, desarrollo, sede electrónica,
   inteligencia artificial, IA, chatbot, datos...). Generar una lista de "dudosas" (coinciden por
   una vía y no por la otra) para revisión manual: excluir hardware, telecomunicaciones puras,
   licencias sin desarrollo, etc., justificando cada exclusión.
3. **Importe**: presupuesto base de licitación sin IVA < 70.000 €. Marcar aparte las que superen
   70k en valor estimado (por prórrogas) y aclarar cómo se tratan los lotes.

## Extracción de pliegos
- Descargar PCAP y PPT a `data/pliegos/<expediente>/`. Extraer el texto con pymupdf/pdfplumber;
  OCR solo si el PDF está escaneado.
- Por cada licitación, rellenar un JSON con esquema fijo:
  - `que_piden`: objeto y trabajos en 3-4 líneas.
  - `cuanto_pagan`: importe sin IVA, con IVA, duración, prórrogas, forma de pago.
  - `baremo`: lista de {criterio, puntos, como_se_calcula}, incluyendo la fórmula del precio y el
    criterio de ofertas anormalmente bajas.
  - `cierre`: fecha y hora exactas, y lugar/medio de presentación.
- **Cada dato con su fuente** (documento + página o apartado). Si un dato no aparece, escribir
  "No consta en los pliegos". PROHIBIDO inventar o completar con supuestos. Si la baja temeraria
  solo remite al art. 149 LCSP / art. 85 RGLCAP, decirlo literalmente.
- Sitios habituales: cuadro resumen o anexos del PCAP para criterios e importes; la forma de pago a
  veces está en el PPT.

## Estructura del proyecto
```
src/        scripts (01_descargar.py, 02_parsear_filtrar.py, 03_pliegos.py, 04_informe.py)
data/raw/   .atom descargados (caché)
data/pliegos/
salida/     candidatas.csv, dudosas.csv, licitaciones.json, RESULTADO.md
DECISIONES.md   criterios, supuestos y exclusiones justificadas
```

## Entregable final: `salida/RESULTADO.md`
1. Metodología breve (fuentes, filtros, nº de entradas procesadas, nº de resultados).
2. Tabla resumen: expediente | órgano | título | importe sin IVA | cierre | enlace.
3. Una ficha por licitación con los 4 bloques (el baremo, en tabla
   `criterio | puntos | cómo se calcula`).
4. Limitaciones y casos dudosos.

## Forma de trabajar
- Plan primero, código después. Pasos pequeños y comprobables; enseñar recuentos tras cada fase.
- Scripts en Python 3, ejecutables por separado y reutilizables (pensando en un cron diario).
- Logs claros por consola (archivos descargados, entradas, filtradas): se va a grabar en vídeo.
- Antes de dar algo por terminado, comprobar a mano 2-3 baremos contra el PDF original.
- Responder siempre en español.
