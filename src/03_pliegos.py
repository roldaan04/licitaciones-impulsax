#!/usr/bin/env python3
"""Fase 3. Descarga PCAP, PPT y anexos de cada candidata y extrae el texto página a página.

Uso: python src/03_pliegos.py [--revisar EXPEDIENTE ...]   (--revisar baja además dudosas concretas)
Lee data/dia.json (grupo == "candidata"). Guarda en data/pliegos/<expediente>/ los
documentos originales, un .txt por PDF con marcas "=== PÁGINA n ===" y un indice.json.
Los datos estructurados (salida/licitaciones.json) se redactan a partir de esos textos
y los valida 04_informe.py.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import pymupdf
import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
PLIEGOS = RAIZ / "data" / "pliegos"
MAX_BYTES = 80_000_000
EXT = {b"%PDF": ".pdf", b"PK\x03\x04": ".zip", b"\xd0\xcf\x11\xe0": ".doc"}


def limpio(s, n=60):
    return re.sub(r"[^\w\-]+", "_", s, flags=re.UNICODE).strip("_")[:n] or "sin_nombre"


def carpeta(r):
    """Carpeta única: expediente (saneado) + hash corto de la clave, por si dos órganos coinciden."""
    h = hashlib.sha1(r["clave"].encode()).hexdigest()[:4]
    return PLIEGOS / f"{limpio(r['expediente'])}_{h}"


def bajar(url, intentos=5):
    url = url.replace("https://contrataciondelestado.es/", "https://contrataciondelsectorpublico.gob.es/")
    err = ""
    for n in range(1, intentos + 1):
        try:
            r = requests.get(url, timeout=(30, 180), headers={"User-Agent": "Mozilla/5.0 (datos abiertos)"})
            r.raise_for_status()
            if not r.content:
                raise IOError("respuesta vacía")
            if len(r.content) > MAX_BYTES:
                raise IOError("documento demasiado grande")
            return r.content, ""
        except (requests.RequestException, IOError) as e:
            err = f"{type(e).__name__}: {str(e)[:150]}"
            time.sleep(3 * n)
    return None, err


def texto_pdf(ruta):
    doc = pymupdf.open(ruta)
    pags = [p.get_text("text", sort=True) for p in doc]
    vacias = [i + 1 for i, p in enumerate(pags) if len(p.strip()) < 40]
    ruta.with_suffix(".txt").write_text(
        "\n".join(f"=== PÁGINA {i} ===\n{p}" for i, p in enumerate(pags, 1)), encoding="utf-8")
    return len(pags), sum(map(len, pags)), vacias


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--revisar", nargs="*", default=[])
    a = ap.parse_args()
    dia = json.loads((RAIZ / "data" / "dia.json").read_text(encoding="utf-8"))
    cands = [r for r in dia["licitaciones"] if r.get("grupo") == "candidata"
             or r["expediente"] in a.revisar]
    for r in cands:
        r.setdefault("clave", f"{r['feed']}|{r['expediente']}|{r['organo']}")
    print(f"Candidatas: {len(cands)}")
    total = fallos = 0
    for i, r in enumerate(cands, 1):
        d = carpeta(r)
        d.mkdir(parents=True, exist_ok=True)
        print(f"[{i}/{len(cands)}] {r['expediente']} | {r['titulo'][:80]}")
        indice, urls = [], set()
        for tipo in ("PCAP", "PPT", "ANEXO"):
            for n, doc in enumerate(r["docs"][tipo], 1):
                if not doc["url"] or doc["url"] in urls:
                    continue
                urls.add(doc["url"])
                base = f"{tipo}{n}_{limpio(Path(doc['nombre']).stem, 40)}"
                info = {"tipo": tipo, "nombre": doc["nombre"], "url": doc["url"]}
                previo = [p for p in d.glob(base + ".*") if p.suffix != ".txt"]
                total += 1
                if previo:
                    ruta, origen = previo[0], "caché"
                else:
                    datos, err = bajar(doc["url"])
                    if datos is None:
                        fallos += 1
                        info["error"] = err
                        indice.append(info)
                        print(f"    {tipo}: ERROR {err}")
                        continue
                    ext = EXT.get(datos[:4], ".html" if b"<html" in datos[:2000].lower() else ".bin")
                    ruta, origen = d / (base + ext), "descargado"
                    ruta.write_bytes(datos)
                info.update(archivo=ruta.name, bytes=ruta.stat().st_size)
                if ruta.suffix == ".pdf":
                    try:
                        info["paginas"], info["caracteres"], info["pags_sin_texto"] = texto_pdf(ruta)
                    except Exception as e:  # PDF dañado o cifrado: se anota y se sigue
                        info["error"] = f"extracción: {e}"
                indice.append(info)
                print(f"    {tipo}: {doc['nombre'][:50]} -> {ruta.name} ({info['bytes'] // 1024} KB, "
                      f"{info.get('paginas', '-')} págs., sin texto: {len(info.get('pags_sin_texto', []))}) "
                      f"[{origen}] {info.get('error', '')}")
        if not indice:
            print("    (el feed no trae URLs de pliegos)")
        (d / "indice.json").write_text(json.dumps(
            {"clave": r["clave"], "expediente": r["expediente"], "enlace": r["enlace"], "docs": indice},
            ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Documentos: {total} | fallos: {fallos}")


if __name__ == "__main__":
    main()
