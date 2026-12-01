#!/usr/bin/env python3
"""Fase 1. Descarga los feeds ATOM de PLACSP (643 y 1044) hacia atrás hasta cubrir una fecha.

Uso: python src/01_descargar.py [--fecha 2026-11-24] [--feeds 643 1044]
La cabecera (.atom sin fecha) está viva y se baja siempre; las páginas con fecha son
inmutables y se cachean en data/raw/<feed>/. El recorrido queda en data/raw/<feed>/cadena.json.
"""
import argparse, datetime as dt, json, re, sys, time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = Path(__file__).resolve().parent.parent
HOST = "https://contrataciondelsectorpublico.gob.es"
FEEDS = {
    "643": HOST + "/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom",
    "1044": HOST + "/sindicacion/sindicacion_1044/PlataformasAgregadasSinMenores.atom",
}
REINTENTOS = 8


def log(m):
    print(f"[{dt.datetime.now():%H:%M:%S}] {m}", flush=True)


def bajar(sesion, url):
    """Descarga completa con reintentos; solo se acepta si el XML llega hasta </feed>."""
    for n in range(1, REINTENTOS + 1):
        try:
            r = sesion.get(url, timeout=(30, 300))
            if r.status_code == 404:
                return None
            r.raise_for_status()
            if not r.content.rstrip().endswith(b"</feed>"):
                raise IOError(f"descarga truncada ({len(r.content)} bytes)")
            return r.content
        except (requests.RequestException, IOError) as e:
            log(f"    intento {n}/{REINTENTOS} fallido: {type(e).__name__}: {str(e)[:120]}")
            time.sleep(min(60, 3 * n))
    raise SystemExit(f"ERROR: no se pudo descargar {url}")


def recorrer(feed, url, fecha):
    destino = RAIZ / "data" / "raw" / feed
    destino.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    cadena, vistos, cubierto = [], set(), False
    log(f"== Feed {feed}: {url}")
    while url and url not in vistos:
        vistos.add(url)
        nombre = urlsplit(url).path.rsplit("/", 1)[-1]
        ruta = destino / nombre
        inmutable = bool(re.search(r"_\d{8}_\d{6}", nombre))
        if inmutable and ruta.exists() and ruta.read_bytes().rstrip().endswith(b"</feed>"):
            datos, origen = ruta.read_bytes(), "caché"
        else:
            datos, origen = bajar(s, url), "descargado"
            if datos is None:
                log(f"  404 en {nombre}: la cadena se corta aquí")
                break
            tmp = ruta.with_suffix(".part")
            tmp.write_bytes(datos)
            tmp.replace(ruta)
        texto = datos.decode("utf-8", "replace")
        fechas = re.findall(r"<updated>([^<]+)</updated>", texto)
        n = len(re.findall(r"<entry>", texto))
        # fechas[0] es la del feed; el resto, las de las entradas
        ent = fechas[1:] or fechas
        cadena.append({"archivo": nombre, "entradas": n, "feed_updated": fechas[0],
                       "min": min(ent), "max": max(ent)})
        log(f"  [{len(cadena):>3}] {nombre}  {len(datos)/1e6:5.1f} MB  {n} entradas  "
            f"{min(ent)[:16]} -> {max(ent)[:16]}  ({origen})")
        # Se para cuando la página entera es anterior a la fecha objetivo (margen incluido)
        if max(ent)[:10] < fecha and fechas[0][:10] < fecha:
            cubierto = True
            break
        m = re.search(r'<link\b[^>]*rel="next"[^>]*>', texto)
        h = re.search(r'href="([^"]+)"', m.group(0)) if m else None
        if h:
            # los enlaces internos usan el dominio antiguo: se conserva solo la ruta
            url = HOST + urlsplit(urljoin(url, h.group(1))).path
        else:
            url = None
    (destino / "cadena.json").write_text(json.dumps(
        {"feed": feed, "fecha_objetivo": fecha, "cubierto": cubierto,
         "generado": dt.datetime.now().isoformat(timespec="seconds"), "paginas": cadena},
        indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"== Feed {feed}: {len(cadena)} archivos, {sum(c['entradas'] for c in cadena)} entradas, "
        f"fecha {fecha} cubierta: {'SÍ' if cubierto else 'NO'}")
    return cubierto


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", default="2026-11-24")
    ap.add_argument("--feeds", nargs="+", default=list(FEEDS))
    a = ap.parse_args()
    ok = [recorrer(f, FEEDS[f], a.fecha) for f in a.feeds]
    sys.exit(0 if all(ok) else 1)
