# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Chiavi FACOLTATIVE di HORUS (2026-11-29): tre fonti in piu' che chiedono una
chiave gratuita personale. Senza chiave tutto il resto funziona come prima.

    firms    NASA FIRMS: punti caldi (incendi) visti dai satelliti VIIRS nelle
             ultime 24 ore, molto piu' dettagliati degli eventi EONET usati
             senza chiave. Chiave: solo l'email, arriva per posta.
    windy    Windy Webcams: webcam pubbliche di tutto il mondo nella zona
             inquadrata, con l'immagine di adesso. Chiave: account Windy
             gratuito (le immagini scadono dopo 10-15 minuti: si ricaricano).
    youtube  YouTube Data API: video recenti girati vicino al centro della
             mappa (come YouTube Geofind). Chiave: progetto Google Cloud con
             "YouTube Data API v3" attivata; 100 ricerche al giorno gratis.

Le chiavi stanno in ~/.config/nxs/<nome>.key (permessi 600), solo su questo
computer: non entrano nella distro e non vengono mai restituite al browser
(il browser sa solo SE sono impostate). Il modulo non importa server.py:
riceve `fetch` (JSON) e `fetch_text` (testo), che passano da Tor se attivo.
"""
import csv
import io
import math
import os
import time
import urllib.parse
from pathlib import Path

CONF = Path.home() / ".config" / "nxs"
NOMI = ("firms", "windy", "youtube")
_CACHE = {}        # chiave cache -> (ts, dati)
_QUOTA = {"giorno": "", "n": 0}   # ricerche YouTube fatte oggi (max 100 gratis)


def leggi(nome):
    env = os.environ.get("NXS_%s_KEY" % nome.upper(), "").strip()
    if env:
        return env
    try:
        return (CONF / ("%s.key" % nome)).read_text().strip()
    except OSError:
        return ""


def stato():
    return {n: bool(leggi(n)) for n in NOMI}


def salva(nome, valore):
    """Valore vuoto = cancella. File 600."""
    if nome not in NOMI:
        return False
    CONF.mkdir(parents=True, exist_ok=True)
    p = CONF / ("%s.key" % nome)
    valore = (valore or "").strip()
    if not valore:
        try:
            p.unlink()
        except OSError:
            pass
        return True
    fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(valore + "\n")
    _CACHE.clear()
    return True


def _cache(k, ttl, crea):
    hit = _CACHE.get(k)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    d = crea()
    _CACHE[k] = (time.time(), d)
    return d


def _pt(lon, lat, props):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": props}


def _centro_raggio(bbox, max_km):
    """bbox = (lamin, lomin, lamax, lomax) -> centro e raggio (km) della vista."""
    la1, lo1, la2, lo2 = bbox
    la, lo = (la1 + la2) / 2, (lo1 + lo2) / 2
    dy = (la2 - la1) * 111 / 2
    dx = (lo2 - lo1) * 111 * math.cos(math.radians(la)) / 2
    return la, lo, max(5, min(max_km, int(math.hypot(dx, dy))))


# --- verifica di una chiave (pulsante "Verifica" nelle Impostazioni) --------
def verifica(nome, fetch, fetch_text):
    k = leggi(nome)
    if not k:
        return {"ok": False, "msg": "Chiave non impostata."}
    q = urllib.parse.quote
    try:
        if nome == "firms":
            t = fetch_text("https://firms.modaps.eosdis.nasa.gov/api/area/csv/%s/"
                           "VIIRS_NOAA20_NRT/12,41,13,42/1" % q(k), timeout=40)
            if t.lstrip().lower().startswith("latitude"):
                return {"ok": True, "msg": "Chiave valida: gli incendi arrivano dai satelliti NASA."}
            return {"ok": False, "msg": "NASA FIRMS ha rifiutato la chiave: %s" % t.strip()[:120]}
        if nome == "windy":
            d = fetch("https://api.windy.com/webcams/api/v3/webcams?limit=1",
                      headers={"x-windy-api-key": k}, timeout=30)
            if isinstance(d, dict) and "webcams" in d:
                return {"ok": True, "msg": "Chiave valida: %s webcam disponibili nel mondo." % d.get("total", "molte")}
            return {"ok": False, "msg": "Windy ha risposto in modo inatteso."}
        if nome == "youtube":
            # videos.list costa 1 unita' della quota generale: non consuma le
            # 100 ricerche al giorno
            d = fetch("https://www.googleapis.com/youtube/v3/videos?part=id"
                      "&chart=mostPopular&maxResults=1&key=%s" % q(k), timeout=30)
            if isinstance(d, dict) and "items" in d:
                return {"ok": True, "msg": "Chiave valida: la ricerca dei video per luogo è attiva."}
            return {"ok": False, "msg": "Google ha risposto in modo inatteso."}
    except Exception as e:                              # noqa: BLE001
        m = str(e)
        if "401" in m or "403" in m or "400" in m:
            return {"ok": False, "msg": "Chiave rifiutata (%s): controlla di averla copiata tutta." % m[:80]}
        return {"ok": False, "msg": "Servizio non raggiungibile ora: %s" % m[:120]}
    return {"ok": False, "msg": "Chiave sconosciuta."}


# --- incendi NASA FIRMS (sostituisce EONET quando c'e' la chiave) ----------
def incendi(fetch_text, max_punti=5000):
    k = leggi("firms")

    def crea():
        t = fetch_text("https://firms.modaps.eosdis.nasa.gov/api/area/csv/%s/"
                       "VIIRS_NOAA20_NRT/world/1" % urllib.parse.quote(k), timeout=90)
        if not t.lstrip().lower().startswith("latitude"):
            raise ValueError("NASA FIRMS: %s" % t.strip()[:120])
        righe = list(csv.DictReader(io.StringIO(t)))

        def frp(r):
            try:
                return float(r.get("frp") or 0)
            except ValueError:
                return 0.0
        righe.sort(key=frp, reverse=True)          # i piu' intensi per primi
        feats = []
        for r in righe[:max_punti]:
            try:
                la, lo = float(r["latitude"]), float(r["longitude"])
            except (KeyError, ValueError):
                continue
            ora = (r.get("acq_time") or "").zfill(4)
            conf = {"h": "alta", "n": "nominale", "l": "bassa"}.get(
                (r.get("confidence") or "").lower(), r.get("confidence") or "?")
            feats.append(_pt(lo, la, {
                "firms": 1, "name": "Punto caldo (incendio)",
                "date": "%s %s:%s UTC" % (r.get("acq_date", ""), ora[:2], ora[2:]),
                "frp": frp(r), "conf": conf,
                "dn": "giorno" if (r.get("daynight") or "").upper() == "D" else "notte",
                "sat": "VIIRS NOAA-20",
                "link": "https://firms.modaps.eosdis.nasa.gov/map/#d:24hrs;@%.3f,%.3f,10z" % (lo, la)}))
        return {"type": "FeatureCollection", "features": feats,
                "fonte": "NASA FIRMS", "totale": len(righe)}
    return _cache("firms", 1800, crea)


# --- webcam Windy nella zona inquadrata -------------------------------------
def webcam(fetch, bbox):
    k = leggi("windy")
    la, lo, r = _centro_raggio(bbox, 250)

    def crea():
        d = fetch("https://api.windy.com/webcams/api/v3/webcams?nearby=%.4f,%.4f,%d"
                  "&limit=50&include=images,location,urls,player" % (la, lo, r),
                  headers={"x-windy-api-key": k}, timeout=40)
        feats = []
        for w in d.get("webcams") or []:
            loc = w.get("location") or {}
            if loc.get("latitude") is None:
                continue
            img = ((w.get("images") or {}).get("current") or {})
            urls = w.get("urls") or {}
            feats.append(_pt(loc.get("longitude"), loc.get("latitude"), {
                "title": w.get("title") or "Webcam",
                "network": "Windy Webcams" + (" · %s" % loc.get("city") if loc.get("city") else ""),
                "image": img.get("preview") or img.get("thumbnail") or "",
                "page": urls.get("detail") or ("https://www.windy.com/webcams/%s" % w.get("webcamId")),
                "view": loc.get("country") or ""}))
        return {"type": "FeatureCollection", "features": feats}
    # le immagini gratuite scadono in 10-15 minuti: cache breve
    return _cache("windy:%.1f,%.1f,%d" % (la, lo, r), 480, crea)


# --- video YouTube girati vicino al centro della mappa ----------------------
def video(fetch, bbox):
    k = leggi("youtube")
    la, lo, r = _centro_raggio(bbox, 300)
    # zone vicine = stessa ricerca: centro agganciato a una griglia
    passo = max(0.25, r / 222.0)
    la, lo = round(la / passo) * passo, round(lo / passo) * passo
    q = urllib.parse.quote

    def crea():
        oggi = time.strftime("%Y-%m-%d")
        if _QUOTA["giorno"] != oggi:
            _QUOTA.update(giorno=oggi, n=0)
        if _QUOTA["n"] >= 90:
            return {"type": "FeatureCollection", "features": [],
                    "hint": "Ricerche YouTube di oggi esaurite (100 al giorno gratis): riprova domani."}
        _QUOTA["n"] += 1
        dopo = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 7 * 86400))
        s = fetch("https://www.googleapis.com/youtube/v3/search?part=snippet&type=video"
                  "&order=date&maxResults=25&location=%.4f,%.4f&locationRadius=%dkm"
                  "&publishedAfter=%s&key=%s" % (la, lo, r, dopo, q(k)), timeout=40)
        ids = [i["id"]["videoId"] for i in s.get("items", []) if i.get("id", {}).get("videoId")]
        if not ids:
            return {"type": "FeatureCollection", "features": [],
                    "hint": "Nessun video degli ultimi 7 giorni in questa zona: sposta o ingrandisci la mappa."}
        v = fetch("https://www.googleapis.com/youtube/v3/videos?part=snippet,recordingDetails"
                  "&id=%s&key=%s" % (",".join(ids), q(k)), timeout=40)
        feats = []
        for n, it in enumerate(v.get("items", [])):
            sn = it.get("snippet") or {}
            loc = ((it.get("recordingDetails") or {}).get("location") or {})
            vla, vlo = loc.get("latitude"), loc.get("longitude")
            esatta = vla is not None and vlo is not None
            if not esatta:                       # posizione non dichiarata: vicino al centro
                ang = n * 2.39996
                vla, vlo = la + 0.08 * math.sin(ang), lo + 0.08 * math.cos(ang)
            th = ((sn.get("thumbnails") or {}).get("medium") or {}).get("url", "")
            feats.append(_pt(vlo, vla, {
                "title": sn.get("title") or "Video",
                "channel": sn.get("channelTitle") or "",
                "date": (sn.get("publishedAt") or "").replace("T", " ")[:16],
                "thumb": th, "esatta": esatta,
                "url": "https://www.youtube.com/watch?v=%s" % it.get("id")}))
        return {"type": "FeatureCollection", "features": feats}
    # 100 ricerche al giorno: cache lunga per zona (arrotondata)
    return _cache("yt:%.2f,%.2f,%d" % (la, lo, r), 1800, crea)
