#!/usr/bin/env python3
"""Fase 2. Parsea los .atom, deduplica y filtra por fecha, temática e importe.

Uso: python src/02_parsear_filtrar.py [--fecha 2026-11-24] [--max 70000]
Salida: salida/candidatas.csv, salida/dudosas.csv, data/dia.json (todo lo publicado ese día)
Si existe src/revision_manual.json, aplica sus decisiones {clave: [INCLUIR|EXCLUIR, motivo]}.
"""
import argparse
import collections
import csv
import json
import re
import sys
from pathlib import Path

from lxml import etree

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
REVISION = RAIZ / "src" / "revision_manual.json"
PARSER = etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True)

# Castellano + catalán/valenciano + gallego + euskera + siglas habituales
PATRONES = [
    r"\bwebs?\b", r"website", r"webgune", r"\binternet\b", r"\bintranet", r"\bportal\w*", r"\bataria\b",
    r"softw", r"programari\b", r"programa\w*\s+inform", r"inform[aáà]tic", r"informatik",
    r"\baplicaci", r"aplicativ", r"aplikazio", r"\bapps?\b", r"plataforma",
    r"desarrollo", r"desenvolupament", r"desenvolvemento", r"garapen",
    r"(?:sede|seu)\s+electr", r"egoitza\s+elektron", r"administraci\w*\s+electr",
    r"(?:inteligencia|intel.{0,2}lig[eè]ncia|intelixencia)\s+artificial", r"adimen\s+artifizial",
    r"machine\s+learning", r"aprendizaje\s+autom", r"chatbot", r"\bbots?\b", r"(?:asistente|assistent)\w*\s+virtual",
    r"\bLLM\b", r"generativ", r"\bdatos\b", r"\bdades\b", r"\bdatu\w*", r"big\s*data",
    r"business\s+intelligence", r"power\s*bi\b", r"analytics", r"digital", r"dixital", r"\bTICS?\b", r"\bTI\b", r"\bIT\b",
    r"sistem\w+\s+d\W?\w*\s*informa", r"sistem\w+\s+d\W?\w*\s*(?:gesti|xesti)", r"informazio[- ]sistem",
    r"\bERP\b", r"\bCRM\b", r"\bSAP\b", r"\bGIS\b", r"\bSIG\b", r"\bCMS\b", r"\bLMS\b", r"moodle", r"wordpress",
    r"drupal", r"liferay", r"\bSaaS\b", r"\bcloud\b", r"\bnube\b", r"\bn[uú]vol\b", r"hosting",
    r"al+o[jt]a\w*ment?o?\s+web", r"licencia\w*\s+(?:de\s+)?(?:uso|soft)", r"llic[eè]nci\w+\s+(?:d.{0,2}[uú]s|de\s+prog)",
    r"ciberseg", r"seguridad\s+inform", r"e-?commerce", r"(?:comercio|comer[çc])\s+electr", r"\bon-?line\b", r"virtual",
    r"\bRPA\b", r"automatiza", r"blockchain", r"gemelo", r"interoperab", r"\bAPIs?\b", r"\bUX\b", r"usabilidad",
    r"videojuego", r"realidad\s+aumentada", r"tecnol[oóò]g", r"metaverso", r"multimedia", r"visor", r"geoportal",
    r"geogr[aáà]fic", r"evolutiv", r"evolutiu", r"e-?learning", r"expediente\w*\s+electr", r"gestor\s+d",
]
CLAVES = re.compile("|".join(PATRONES), re.I)
CLAVE_IA = re.compile(r"\bI\.?A\b")  # en mayúsculas, para no casar con sílabas sueltas


def claves(texto):
    v = {m.group(0).strip().lower() for m in CLAVES.finditer(texto)}
    if CLAVE_IA.search(texto):
        v.add("IA")
    return sorted(v)


def t(el, ruta):
    x = el.find(ruta) if el is not None else None
    return x.text.strip() if x is not None and x.text else ""


def num(s):
    try:
        return float(s)
    except ValueError:
        return None


def parsear(e, feed, archivo):
    c = e.find("{*}ContractFolderStatus")
    if c is None:
        return None
    pp = c.find("{*}ProcurementProject")
    b = pp.find("{*}BudgetAmount") if pp is not None else None
    tp = c.find("{*}TenderingProcess")
    anuncios = []
    for v in c.findall("{*}ValidNoticeInfo"):
        tipo = t(v, "{*}NoticeTypeCode")
        for a in v.findall("{*}AdditionalPublicationStatus"):
            for d in a.iter("{*}IssueDate"):
                anuncios.append([tipo, t(a, "{*}PublicationMediaName"), (d.text or "").strip()[:10]])
    lotes = []
    for lo in c.findall("{*}ProcurementProjectLot"):
        lp = lo.find("{*}ProcurementProject")
        lotes.append({"id": t(lo, "{*}ID"), "nombre": t(lp, "{*}Name"),
                      "sin_iva": num(t(lp, "{*}BudgetAmount/{*}TaxExclusiveAmount")),
                      "cpv": [x.text for x in lp.iter("{*}ItemClassificationCode")] if lp is not None else []})
    docs = {}
    for k, et in (("PCAP", "LegalDocumentReference"), ("PPT", "TechnicalDocumentReference"),
                  ("ANEXO", "AdditionalDocumentReference")):
        docs[k] = [{"nombre": t(d, "{*}ID"), "url": t(d, "{*}Attachment/{*}ExternalReference/{*}URI")}
                   for d in c.findall("{*}" + et)]
    docs["GENERAL"] = [{"nombre": t(d, ".//{*}FileName") or t(d, ".//{*}ID"), "url": t(d, ".//{*}URI"),
                        "tipo": t(d, ".//{*}DocumentTypeCode")} for d in c.findall("{*}GeneralDocument")]
    dl = tp.find("{*}TenderSubmissionDeadlinePeriod") if tp is not None else None
    per = pp.find("{*}PlannedPeriod") if pp is not None else None
    dur = per.find("{*}DurationMeasure") if per is not None else None
    criterios = [{"tipo": t(a, "{*}AwardingCriteriaTypeCode"), "desc": t(a, "{*}Description"),
                  "peso": t(a, "{*}WeightNumeric"), "nota": t(a, "{*}Note")}
                 for a in c.iter("{*}AwardingCriteria")]
    link = e.find("{*}link")
    return {
        "feed": feed, "archivo": archivo, "id": t(e, "{*}id"), "updated": t(e, "{*}updated"),
        "expediente": t(c, "{*}ContractFolderID"),
        "organo": t(c, "{*}LocatedContractingParty/{*}Party/{*}PartyName/{*}Name"),
        "titulo": t(pp, "{*}Name") or t(e, "{*}title"),
        "estado": t(c, "{*}ContractFolderStatusCode"),
        "tipo_contrato": t(pp, "{*}TypeCode"),
        "sin_iva": num(t(b, "{*}TaxExclusiveAmount")), "con_iva": num(t(b, "{*}TotalAmount")),
        "valor_estimado": num(t(b, "{*}EstimatedOverallContractAmount")),
        "cpv": [x.text for x in pp.findall("{*}RequiredCommodityClassification/{*}ItemClassificationCode")]
               if pp is not None else [],
        "procedimiento": t(tp, "{*}ProcedureCode"), "urgencia": t(tp, "{*}UrgencyCode"),
        "cierre": (t(dl, "{*}EndDate") + " " + t(dl, "{*}EndTime")).strip(),
        "cierre_nota": t(dl, "{*}Description"),
        "duracion": f"{dur.text} {dur.get('unitCode')}" if dur is not None else "",
        "periodo": [t(per, "{*}StartDate"), t(per, "{*}EndDate")],
        "criterios": criterios, "lotes": lotes, "docs": docs, "anuncios": anuncios,
        "enlace": link.get("href") if link is not None else "",
    }


def fecha_licitacion(r):
    """Devuelve (primera, todas) de los anuncios de licitación DOC_CN.
    Manda el perfil del contratante; si no hay, se usa cualquier otro medio."""
    cn = [(m, d) for tp, m, d in r["anuncios"] if tp == "DOC_CN" and d]
    perfil = [d for m, d in cn if "perfil" in m.lower()]
    ds = sorted(perfil or [d for _, d in cn])
    return (ds[0] if ds else ""), ds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", default="2026-11-24")
    ap.add_argument("--max", type=float, default=70000)
    ap.add_argument("--feeds", nargs="+", default=["643", "1044"])
    a = ap.parse_args()
    unicas, brutas = {}, collections.Counter()
    for feed in a.feeds:
        base = RAIZ / "data" / "raw" / feed
        cadena = json.loads((base / "cadena.json").read_text(encoding="utf-8"))
        if not cadena["cubierto"]:
            print(f"AVISO: el feed {feed} no llegó a cubrir la fecha objetivo")
        for pag in cadena["paginas"]:
            raiz = etree.parse(str(base / pag["archivo"]), PARSER).getroot()
            for e in raiz.findall("{*}entry"):
                brutas[feed] += 1
                r = parsear(e, feed, pag["archivo"])
                if not r:
                    continue
                k = (r["expediente"].strip().lower(), r["organo"].strip().lower())
                if k not in unicas or r["updated"] > unicas[k]["updated"]:
                    unicas[k] = r
    print(f"Entradas leídas: {sum(brutas.values())} {dict(brutas)}")
    print(f"Expedientes únicos (expediente + órgano): {len(unicas)}")

    dia = []
    for r in unicas.values():
        r["fecha_pub"], r["fechas_cn"] = fecha_licitacion(r)
        if r["fecha_pub"] == a.fecha:
            r["tipo_fecha"] = "primera"
        elif a.fecha in r["fechas_cn"]:
            r["tipo_fecha"] = "republicacion"
        elif (not r["fecha_pub"] and r["estado"] in ("PUB", "EV")
              and any(d == a.fecha for _, _, d in r["anuncios"])):
            # red de seguridad: en plazo/evaluación, sin DOC_CN y con otro anuncio ese día
            r["tipo_fecha"] = "sin_DOC_CN"
        else:
            continue
        dia.append(r)
    tipos = collections.Counter(f"{r['feed']}/{r['tipo_fecha']}" for r in dia)
    print(f"Con anuncio el {a.fecha}: {len(dia)} {dict(tipos)}")

    rev = json.loads(REVISION.read_text(encoding="utf-8")) if REVISION.exists() else {}
    cand, dud, fuera = [], [], []
    for r in dia:
        cpvs = r["cpv"] + [c for lo in r["lotes"] for c in lo["cpv"]]
        r["cpv_ti"] = sorted({c for c in cpvs if c and c[:2] in ("72", "48")})
        r["claves"] = claves(" | ".join([r["titulo"]] + [lo["nombre"] for lo in r["lotes"]]))
        r["clave"] = f"{r['feed']}|{r['expediente']}|{r['organo']}"
        if not (r["cpv_ti"] or r["claves"]):
            continue
        s = r["sin_iva"]
        importe_ok = s is not None and 0 < s < a.max
        lote_ok = [lo["id"] for lo in r["lotes"] if lo["sin_iva"] and 0 < lo["sin_iva"] < a.max]
        avisos = []
        if importe_ok and (r["valor_estimado"] or 0) >= a.max:
            avisos.append("valor estimado >= límite")
        if not importe_ok and lote_ok:
            avisos.append("lotes < límite: " + ",".join(lote_ok))
        if not s:
            avisos.append("importe ausente o 0")
        if r["tipo_fecha"] != "primera":
            avisos.append("anuncio: " + r["tipo_fecha"])
        r["avisos"] = "; ".join(avisos)
        r["via"] = ("CPV+clave" if r["cpv_ti"] and r["claves"]
                    else "solo CPV" if r["cpv_ti"] else "solo clave")
        if s and not importe_ok:
            r["grupo"] = "fuera_importe"
            fuera.append(r)
            continue
        if r["clave"] in rev:
            r["decision"], r["motivo"] = rev[r["clave"]]
        elif r["via"] == "CPV+clave" and importe_ok and r["tipo_fecha"] == "primera":
            r["decision"], r["motivo"] = "INCLUIR", "automático: CPV y palabra clave"
        else:
            r["decision"], r["motivo"] = "REVISAR", "pendiente de revisión manual"
        r["grupo"] = "candidata" if r["decision"] == "INCLUIR" else "dudosa"
        (cand if r["decision"] == "INCLUIR" else dud).append(r)

    cols = ["decision", "motivo", "via", "feed", "expediente", "organo", "titulo", "sin_iva", "con_iva",
            "valor_estimado", "cpv", "claves", "estado", "procedimiento", "cierre", "fecha_pub",
            "tipo_fecha", "n_lotes", "avisos", "enlace", "url_pcap", "url_ppt", "clave"]
    for nombre, filas in (("candidatas", cand), ("dudosas", dud)):
        with open(RAIZ / "salida" / f"{nombre}.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, cols, delimiter=";", extrasaction="ignore")
            w.writeheader()
            for r in sorted(filas, key=lambda x: (x["via"], x["titulo"])):
                w.writerow({**r, "cpv": ",".join(r["cpv"]), "claves": ",".join(r["claves"]),
                            "n_lotes": len(r["lotes"]),
                            "url_pcap": " ".join(d["url"] for d in r["docs"]["PCAP"]),
                            "url_ppt": " ".join(d["url"] for d in r["docs"]["PPT"])})
    print(f"Temática TI (CPV 72/48 o palabra clave): {len(cand) + len(dud) + len(fuera)}")
    print(f"  fuera por importe >= {a.max:.0f} EUR: {len(fuera)}")
    print(f"  CANDIDATAS: {len(cand)} | DUDOSAS/EXCLUIDAS: {len(dud)} "
          f"(sin revisar: {sum(r['decision'] == 'REVISAR' for r in dud)})")
    (RAIZ / "data" / "dia.json").write_text(json.dumps(
        {"fecha": a.fecha, "brutas": dict(brutas), "unicas": len(unicas),
         "licitaciones": dia}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
