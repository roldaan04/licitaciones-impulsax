#!/usr/bin/env python3
"""Fase 4. Valida salida/licitaciones.json contra el feed y los pliegos y genera salida/RESULTADO.md.

Uso: python src/04_informe.py   (termina con código 1 si la validación encuentra errores)
"""
import json
import re
import sys
from importlib import import_module
from pathlib import Path

import pymupdf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
carpeta = import_module("03_pliegos").carpeta
RAIZ = Path(__file__).resolve().parent.parent
PAGOS = [("sin_iva", "Importe sin IVA"), ("con_iva", "Importe con IVA"), ("valor_estimado", "Valor estimado"),
         ("duracion", "Duración"), ("prorrogas", "Prórrogas"), ("forma_pago", "Forma de pago")]


def eur(x):
    return "No consta" if x is None else f"{x:,.2f} €".replace(",", "@").replace(".", ",").replace("@", ".")


def celda(s):
    return str(s).replace("|", "\\|").replace("\n", " ").strip()


def fecha_es(s):
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)(?: (\d\d:\d\d))?", s or "")
    return f"{m[3]}/{m[2]}/{m[1]}" + (f" {m[4]}" if m[4] else "") if m else "No consta"


def validar(fichas, cands):
    errores = []
    claves = [f["clave"] for f in fichas]
    for k in set(cands) - set(claves):
        errores.append(f"candidata sin ficha: {k}")
    for k in set(claves) - set(cands):
        errores.append(f"ficha que no es candidata: {k}")
    if len(claves) != len(set(claves)):
        errores.append("hay fichas duplicadas")
    for f in fichas:
        r = cands.get(f["clave"])
        if not r:
            continue
        ex, d = r["expediente"], carpeta(r)
        pags = {}
        for p in d.glob("*.pdf"):
            pags.setdefault(re.sub(r"\d.*", "", p.name), []).append(pymupdf.open(p).page_count)
        datos = ([f["que_piden"], f["baja_temeraria"]] + [f["cuanto_pagan"][k] for k, _ in PAGOS]
                 + list(f["cierre"].values()) + f["baremo"])
        for x in datos:
            fte = x.get("fuente", "")
            if not fte:
                errores.append(f"{ex}: dato sin fuente: {str(x)[:80]}")
            # página citada <= páginas del documento (el «Cuadro» es un anexo)
            for doc, n1, n2 in re.findall(r"(PCAP|PPT|[Cc]uadro)[^;.]*?p\. (\d+)(?:-(\d+))?", fte):
                tipo = "ANEXO" if doc.lower() == "cuadro" else doc
                if int(n2 or n1) > max(pags.get(tipo, [0])):
                    errores.append(f"{ex}: página inexistente en {doc}: {fte}")
        puntos = [b["puntos"] for b in f["baremo"]]
        if None not in puntos and sum(puntos) != 100:
            errores.append(f"{ex}: el baremo suma {sum(puntos)}, no 100")
        for campo in ("sin_iva", "con_iva", "valor_estimado"):
            if r[campo] is not None and eur(r[campo]) not in f["cuanto_pagan"][campo]["texto"]:
                errores.append(f"{ex}: {campo} no coincide con el feed ({eur(r[campo])})")
        if fecha_es(r["cierre"]).replace(" ", ", ") != f["cierre"]["fecha_hora"]["texto"]:
            errores.append(f"{ex}: el cierre no coincide con el feed ({r['cierre']})")
    return errores


def tabla_casos(filas, con_fecha=False):
    out = ["| Expediente | Órgano | Título | Sin IVA (feed) | " + ("Primer anuncio | " if con_fecha else "") + "Motivo |",
           "|---|---|---|---:|" + ("---|" if con_fecha else "") + "---|"]
    for r in filas:
        fila = [f"[{celda(r['expediente'])}]({r['enlace']})", celda(r["organo"]), celda(r["titulo"][:130]), eur(r["sin_iva"])]
        if con_fecha:
            fila.append(fecha_es(r["fecha_pub"]))
        out.append("| " + " | ".join(fila + [celda(r["motivo"])]) + " |")
    return out


def main():
    dia = json.loads((RAIZ / "data" / "dia.json").read_text(encoding="utf-8"))
    todas = dia["licitaciones"]
    cands = {r["clave"]: r for r in todas if r.get("grupo") == "candidata"}
    dudosas = [r for r in todas if r.get("grupo") == "dudosa"]
    fuera = [r for r in todas if r.get("grupo") == "fuera_importe"]
    fichas = json.loads((RAIZ / "salida" / "licitaciones.json").read_text(encoding="utf-8"))

    errores = validar(fichas, cands)
    pendientes = [r for r in dudosas if r["decision"] == "REVISAR"]
    print(f"Fichas: {len(fichas)} | candidatas: {len(cands)} | errores: {len(errores)} | sin revisar: {len(pendientes)}")
    for e in errores:
        print("  ERROR", e)
    if errores or pendientes:
        sys.exit("No se genera RESULTADO.md: corrige los errores o completa la revisión manual.")

    primeras = [r for r in todas if r["tipo_fecha"] == "primera"]
    otras = [r for r in todas if r["tipo_fecha"] != "primera"]
    n_ti = len(cands) + len(dudosas) + len(fuera)
    o = [f"# Licitaciones de desarrollo web, software e IA publicadas el {fecha_es(dia['fecha'])}", "",
         f"**Resultado: {len(fichas)} licitaciones** con presupuesto base sin IVA inferior a 70.000 €.", "",
         "## 1. Metodología", "",
         "- **Fuentes:** feeds ATOM oficiales de PLACSP, 643 (perfiles alojados en la plataforma) y 1044 "
         "(plataformas agregadas, sin contratos menores), y los documentos que enlazan. Sin scraping.",
         f"- **Entradas leídas:** {sum(dia['brutas'].values())} (643: {dia['brutas']['643']}; 1044: {dia['brutas']['1044']}), "
         f"que son {dia['unicas']} expedientes únicos. De cada uno se usa la versión más reciente descargada.",
         f"- **Fecha:** {len(todas)} expedientes tienen un anuncio de ese día. En {len(primeras)} es el primer anuncio de "
         f"licitación (DOC_CN). Los otros {len(otras)} son publicaciones posteriores de un anuncio anterior o no traen DOC_CN.",
         f"- **Temática:** {n_ti} de los {len(todas)} tienen CPV 72/48 o una palabra clave (en castellano, catalán, gallego o euskera).",
         f"- **Importe:** {len(fuera)} de esos {n_ti} llegan o superan los 70.000 € sin IVA. Los otros {n_ti - len(fuera)} tienen "
         f"una decisión motivada: {len(cands)} incluidos y {len(dudosas)} excluidos.",
         "- **Pliegos:** cada dato lleva su documento y página. La página es la del PDF, que puede no coincidir con la "
         "impresa. «Feed» es el XML oficial. Los pliegos en catalán se han resumido en castellano. "
         "Las fórmulas en imagen y el cuadro girado de Santander se han leído sobre la página.", "",
         "Los criterios completos están en [DECISIONES.md](../DECISIONES.md).", "",
         "## 2. Tabla resumen", "",
         "| Expediente | Órgano | Título | Importe sin IVA | Cierre | Enlace |", "|---|---|---|---:|---|---|"]
    for f in fichas:
        r = cands[f["clave"]]
        marca = " (1)" if (r["valor_estimado"] or 0) >= 70000 else ""
        marca += " (2)" if f["baremo"][0]["puntos"] is None else ""
        o.append(f"| {celda(r['expediente'])} | {celda(r['organo'])} | {celda(f['titulo_corto'])} | "
                 f"{eur(r['sin_iva'])}{marca} | {f['cierre']['fecha_hora']['texto']} | [Ver]({r['enlace']}) |")
    o += ["", "(1) El valor estimado supera los 70.000 € por las prórrogas y modificaciones. Se incluye porque el filtro usa "
          "el presupuesto base sin IVA.", "",
          "(2) El importe es el del feed, porque el cuadro con el importe y el baremo no está entre los documentos enlazados.", "",
          "## 3. Fichas", ""]
    for i, f in enumerate(fichas, 1):
        r = cands[f["clave"]]
        o += [f"### 3.{i}. {f['titulo_corto']}", "",
              f"**Expediente:** {r['expediente']} · **Órgano:** {r['organo']} · **Feed:** {r['feed']} · "
              f"**CPV:** {', '.join(r['cpv'])} · [Enlace oficial]({r['enlace']})", "",
              "#### Qué piden", "", f["que_piden"]["texto"], "", f"*Fuente: {f['que_piden']['fuente']}*", "",
              "#### Cuánto pagan", "", "| Concepto | Dato | Fuente |", "|---|---|---|"]
        o += [f"| {n} | {celda(f['cuanto_pagan'][k]['texto'])} | {celda(f['cuanto_pagan'][k]['fuente'])} |" for k, n in PAGOS]
        o += ["", "#### Baremo", "", "| Criterio | Puntos | Cómo se calcula | Fuente |", "|---|---:|---|---|"]
        for b in f["baremo"]:
            pts = "No consta" if b["puntos"] is None else b["puntos"]
            o.append(f"| {celda(b['criterio'])} | {pts} | {celda(b['como_se_calcula'])} | {celda(b['fuente'])} |")
        bt, ci = f["baja_temeraria"], f["cierre"]
        o += ["", f"**Ofertas anormalmente bajas:** {bt['texto']} *Fuente: {bt['fuente']}*", "",
              "#### Cierre", "",
              f"- **Fecha y hora:** {ci['fecha_hora']['texto']}. *Fuente: {ci['fecha_hora']['fuente']}*",
              f"- **Presentación:** {ci['medio']['texto']}. *Fuente: {ci['medio']['fuente']}*", ""]
        if f["notas"]:
            o += ["**A tener en cuenta:**", ""] + [f"- {n}" for n in f["notas"]] + [""]

    exc = sorted((r for r in dudosas if r["tipo_fecha"] == "primera" and r["cpv_ti"]), key=lambda r: r["titulo"])
    rep = sorted((r for r in dudosas if r["tipo_fecha"] != "primera" and r["cpv_ti"]), key=lambda r: r["titulo"])
    resto = len(dudosas) - len(exc) - len(rep)
    o += ["## 4. Limitaciones y casos dudosos", "", "### 4.1. Datos que faltan o no cuadran", "",
          "- **Mobility Lab (2026-02):** falta el Cuadro de Características. No constan los puntos, la fórmula del precio, "
          "los parámetros de baja temeraria ni el importe con IVA. El importe sin IVA y el cierre salen solo del feed.",
          "- **Burgos:** la fórmula del precio parece invertida y hay un baile de cifras en el importe con IVA. "
          "La fórmula se copia tal cual.",
          "- **Santander:** el baremo no dice cuántos puntos dan 5 entornos.",
          "- **Calviá:** no hay escala de puntos para los criterios 2.2 y 2.4. La baja temeraria remite a «los indicados reglamentariamente».",
          "- **Tarragona:** no se definen Ov, Om ni P en la fórmula, ni cómo se consiguen los 10 puntos de explotación de datos.",
          "- **Reus:** no se fija ninguna prórroga.",
          "- **ICUB:** no se ha contrastado el cierre con el DOUE, que es el que prevalece.",
          "- **AMTEGA (PcPG/2026/829652), excluida:** el feed no enlaza pliegos y se ha decidido por el título. El feed da "
          "29.040 € sin IVA y 24.000 € de valor estimado. Como 24.000 × 1,21 = 29.040, el primero podría llevar IVA. "
          "En ambos casos está por debajo de 70.000 €.", "",
          "### 4.2. Casos frontera incluidos", "",
          "Un criterio más estricto podría dejar fuera GLPI (Tarragona), Burgos, DocuWare (Santander), los clubes de lectura "
          "(Madrid) y Mobility Lab. El motivo de cada uno está en `candidatas.csv`.", "",
          "### 4.3. Excluidas con CPV 72/48 y primer anuncio ese día", "",
          "Si se aceptaran las licencias de software sin desarrollo, habría que recuperar de aquí las que lo son.", ""]
    o += tabla_casos(exc)
    o += ["", "### 4.4. Con CPV 72/48, pero sin primer anuncio de licitación ese día", "",
          "Solo entrarían si también contaran las publicaciones posteriores, y cada una tendría que pasar además el filtro "
          "temático. «No consta» indica que no hay DOC_CN.", ""]
    o += tabla_casos(rep, True)
    o += ["", f"Las otras {resto} excluidas coinciden solo por palabra clave. Están, con su motivo, en `dudosas.csv`.", "",
          "### 4.5. Límites del método", "",
          "- Los feeds se recorrieron desde el 30/11/2026 hasta el 23/11/2026 (643) y el 20/11/2026 (1044). Un anuncio del 24/11 que se "
          "agregara después de la descarga no aparecería.",
          "- Las rectificaciones posteriores a la descarga no están recogidas. Antes de presentarse, hay que mirar el enlace oficial.",
          "- El importe se filtra por el total del expediente, no por lote. P4103400J-2026/000463-PCA queda fuera "
          "(675.000 € en total), aunque su lote 3 es de 68.471,13 €.",
          "- Los títulos sin CPV 72/48 ni palabra clave solo se repasaron por encima y en parte: un contrato TI con un título genérico y otro CPV podría faltar.",
          "- Los contratos menores (sindicación 1143) quedan fuera del alcance.", ""]
    (RAIZ / "salida" / "RESULTADO.md").write_text("\n".join(o), encoding="utf-8")
    print(f"Generado salida/RESULTADO.md ({len(o)} líneas)")


if __name__ == "__main__":
    main()
