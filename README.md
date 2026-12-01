Prueba técnica realizada con Claude Code para ImpulsaX, en la cual se pide:

> Saca todas las licitaciones publicadas el 24 de noviembre de 2026 en España relacionadas con desarrollo web, software e inteligencia artificial, con un importe inferior a 70.000 €.
>
> Para cada licitación queremos sus datos básicos (número de expediente, órgano de contratación, título y enlace directo) y estos 4 bloques sacados directamente de los pliegos (PCAP/PPT):
>
> - **Qué piden:** objeto y trabajos, en 3-4 líneas.
> - **Cuánto pagan:** importe sin y con IVA, duración, prórrogas y forma de pago.
> - **Baremo:** tabla con `criterio | puntos | cómo se calcula` (incluye la fórmula del precio y el criterio de anormalidad/baja temeraria).
> - **Cierre:** fecha y hora exacta, y dónde se presenta.

## Qué se ha hecho

Con scripts en Python se han descargado los datos abiertos oficiales de PLACSP (sindicaciones 643 y 1044) y se han filtrado por fecha, temática e importe (menos de 70.000 € sin IVA). Después, con Claude Code, se han revisado las candidatas y se han redactado las fichas a partir de los pliegos, indicando la fuente de cada dato. Cuando un dato no se ha podido obtener, se indica.

El resultado final, con 8 licitaciones, está en [RESULTADO.md](salida/RESULTADO.md).
