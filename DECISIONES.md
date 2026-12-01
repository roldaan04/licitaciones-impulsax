# Decisiones, supuestos y exclusiones

Recuentos del 24/11/2026, con los feeds descargados el 30/11 y el 01/12/2026.

## 1. Fuentes y descarga

- **643:** 30 archivos y 14.651 entradas. **1044:** 14 archivos y 6.220 entradas. Son 18.518 expedientes únicos.
- La URL del 1044 (`.../sindicacion_1044/PlataformasAgregadasSinMenores.atom`) se ha comprobado en la
  [página de datos abiertos de Hacienda](https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/LicitacionesAgregacion.aspx).
- Se sigue `rel="next"` desde la cabecera hasta una página anterior al 24/11. Así también entran las versiones posteriores de cada expediente.
- La cabecera está viva y se baja en cada ejecución. Las páginas con fecha en el nombre se cachean. Un archivo solo vale si termina en `</feed>`.
- Los enlaces internos usan el dominio antiguo (`contrataciondelestado.es`). Para descargar se usa el actual.
- **Contratos menores (1143): fuera del alcance.** No son licitaciones abiertas.
- No se ha hecho scraping de PLACSP ni de los portales autonómicos: solo se han usado los feeds y los documentos que enlazan.

## 2. Deduplicación

- La clave es expediente + órgano, y se conserva la entrada con `<updated>` más reciente.
- Comprobación con el identificador de cada entrada: hay 18.520 identificadores para 18.518 claves. Ninguna de las colisiones
  afecta a un anuncio de licitación (DOC_CN) del 24/11. Tampoco hay títulos de ese día repetidos entre los dos feeds.

## 3. Fecha

- Cuenta el **primer** anuncio de licitación (`DOC_CN`, `IssueDate`), no `<updated>`. Manda el perfil del contratante;
  los demás medios solo se usan si no hay fecha del perfil.
- Un expediente puede tener varios DOC_CN. Si el 24/11 no es el primero, se trata como **publicación posterior** y se excluye.
  El feed no dice si es una rectificación, una ampliación u otro cambio.
- Como red de seguridad, se revisan los expedientes en estado PUB o EV con algún anuncio del 24/11 y sin DOC_CN. Hay 3. Solo uno es de TI
  (0098-26) y se excluye: son licencias de backup.
- Total: 789 expedientes, de los que 575 tienen su primer anuncio ese día (414 en el 643 y 161 en el 1044), 211 son publicaciones posteriores y 3 no tienen DOC_CN.

## 4. Temática

- Se buscan CPV 72* y 48* en el expediente y en los lotes, y palabras clave en el título y los lotes. Las palabras clave cubren castellano,
  catalán, gallego y euskera. Hay 111 coincidencias.
- **Se incluye** el desarrollo, la implantación, la evolución o el mantenimiento de software, web o IA. También el software como servicio y
  la asistencia técnica de proyectos web.
- **Se excluyen** las licencias y suscripciones sin desarrollo, el hardware, las telecomunicaciones y los objetos ajenos a la TI.
- La fase 2 incluye automáticamente las que tienen CPV y palabra clave. Aquí la revisión manual ha decidido las 54 por debajo del límite o
  sin importe, y sus decisiones mandan. Están en `src/revision_manual.json`.
- Algunas exclusiones se han decidido solo con el título, los lotes y el CPV, sin leer el pliego. Cuando el motivo se apoya en el PPT, cita la página.
- **Control de pérdidas:** se repasaron títulos recortados de las licitaciones con primer anuncio ese día, sin coincidencias y con menos
  de 70.000 € o sin importe. Solo se miraron ciertas familias de CPV, sin obras. No se añadió ninguna, pero no es una garantía total.
  PAS 05 - 2026 (sostenibilidad urbana) y 7848/2026 (coordinación de un proyecto) se miraron con el título completo y no son de TI.

### Casos frontera incluidos

| Expediente | Por qué entra | Por qué es dudoso |
|---|---|---|
| 8004330008-2026-0011604 (Tarragona) | SaaS con alojamiento y mantenimiento avanzado | No es un desarrollo a medida |
| 2026000129/SERV/HAC (Burgos) | CPV 72, mantenimiento adaptativo y horas para integraciones | Es mantenimiento de software existente |
| 310/26 (Santander) | Incluye 50 h de adaptación o migración | Las licencias son la prestación principal |
| 300/2026/00590 (Madrid) | Plataforma web personalizable con mantenimiento | CPV 30211300 e incluye licencias de ebooks |
| 2026-02 (Mobility Lab) | Incluye nuevas funcionalidades web y trabajos de CRM | El objeto principal es la comunicación (CPV 79340000) |

### Exclusiones más discutibles

| Expediente | Motivo |
|---|---|
| PcPG/2026/829652 (AMTEGA, Invox) | Suscripción de software comercial. El feed no enlaza pliegos: se ha decidido por el título |
| 914787/26 (AMB, BIMcollab) | Renovación de suscripciones |
| 2611MS04 (CCMA, Red Hat) | Renovación de suscripciones |
| 2026/CO_SSUM/0046 (Vitoria, CA-Plex) | Soporte y mantenimiento de 10 licencias que ya tienen |
| 2026CONTRA000112 (Antequera, Autodesk) | Compra de 3 licencias. Decidido por el título |
| 26/ANT/59252 (Universidad de Sevilla, ChemDraw) | Licencia con soporte |
| PR-2027-50 (Generalitat) | Anonimización y revisión manual de documentos, pese al CPV 72512000 |
| LIC_000014/2026 (Menorca) | Equipos y una licencia AutoCAD. Decidido por los lotes |
| S-04790-2026 (RTVE) | Fibra y firewall: telecomunicaciones |
| 1126.1026R (Diputación de Cáceres) | Megafonía: hardware, pese al CPV 48952000. Decidido por el título |
| 962/2026 (Parlamento Vasco) | Según el PPT (p. 2-3), mantenimiento de servidores, cintas y centralita |

Los motivos de las 46 exclusiones están en `salida/dudosas.csv`. Las que tienen CPV 72/48 aparecen también en `salida/RESULTADO.md`,
incluidas las publicaciones posteriores, como Galdakao 1223/2026 (primer anuncio el 20/11) e IHOBE 1952 (02/11).

## 5. Importe

- El límite es `TaxExclusiveAmount` < 70.000 € en el total del expediente. Se descartan 57 de las 111 coincidencias. Si falta el importe o es 0, se revisa a mano.
- **Valor estimado:** no se usa para excluir, pero se avisa. Solo lo supera el ICUB (006_26001719): su base de 57.953,80 € es de
  1 año (PCAP p. 4-7), y sus 278.178,24 € de valor estimado suman 3 años de prórroga y un 20 % de modificaciones.
- **Lotes:** no se filtra lote a lote. P4103400J-2026/000463-PCA queda fuera (675.000 € en total), aunque su lote 3
  (redes, comunicaciones e informática) es de 68.471,13 €.
- **AMTEGA:** el feed da 29.040 € sin IVA y 24.000 € de valor estimado. Como 24.000 × 1,21 = 29.040, el primero podría llevar IVA.
  No cambia el filtro, porque ambos están por debajo del límite.

## 6. Extracción de los pliegos

- El texto se extrae con PyMuPDF, página a página. Las páginas citadas son las del PDF. Ninguna página de los pliegos de las 8 incluidas
  ha salido sin texto, así que no se ha usado OCR.
- `salida/licitaciones.json` se ha redactado leyendo las partes relevantes de los pliegos, no con una extracción automática. Para otro día
  hay que rehacer la revisión manual y las fichas: las fases 1 y 2 sí sirven para un cron.
- Se han mirado como imagen las páginas donde el texto no era fiable: el cuadro de Santander (p. 4-11, 13 y 14) y las fórmulas de Madrid (p. 41),
  Tarragona (p. 41) e ICUB (p. 21).
- **Comprobación contra el PDF:** el baremo de Santander se ha comprobado entero en la imagen. También se han mirado la baja temeraria
  de Reus (p. 15), la fórmula de Burgos (p. 8) y el precio y el criterio 2.1 de Calviá (p. 12). El resto se ha leído en el texto extraído.
- El día y la hora de cierre salen del feed. Cuando el pliego da el plazo o la hora, se cita al lado. No se han recalculado los días hábiles.
- «No consta en los pliegos» se refiere a los documentos que enlaza el feed. Las erratas se copian tal cual y se avisan.
- `04_informe.py` comprueba que cada dato tenga fuente, que las páginas citadas existan, que los baremos con puntos sumen 100 y que los
  importes y el cierre coincidan con el feed. No comprueba que el resumen refleje bien lo que dice el pliego.


## 7. Cómo reproducirlo

```
pip install pymupdf requests lxml
python src/01_descargar.py --fecha 2026-11-24
python src/02_parsear_filtrar.py --fecha 2026-11-24
python src/03_pliegos.py        # --revisar EXPEDIENTE baja también los pliegos de una dudosa
python src/04_informe.py        # valida las fichas y genera salida/RESULTADO.md
```
