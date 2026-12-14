# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Bollettini dei CERT nazionali (2026-12-12).

Cosa chiedono di fare le autorita' (patch urgenti, campagne in corso, avvisi),
accanto a cio' che HORUS mostra gia' (vittime ransomware, C2, KEV). Fonti
PUBBLICHE e senza chiave, lette dai loro feed RSS/Atom ufficiali.

- Un elenco unico, ordinato per data, con gravita' stimata (parole chiave della
  fonte: CERT-Bund e CERT-FR la dichiarano; KEV = sfruttata davvero -> critico).
- CVE citate arricchite con KEV (CISA) ed EPSS (FIRST: probabilita' di
  sfruttamento nei prossimi 30 giorni).
- Indicatori semplici estratti dal testo (CVE, IPv4, domini "defangati").
- Cache 30 minuti; se una fonte non risponde resta la sua ultima copia buona e
  non la si riprova a raffica (5 minuti).

Le fonti con stato "verifica" NON si interrogano: al controllo del 12/12/2026
rifiutavano le richieste automatiche (403) o non rispondevano. Si attivano solo
dopo aver trovato il loro canale ufficiale per i programmi: MAI aggirare le
protezioni di un sito.
"""
from __future__ import annotations

import hashlib
import html
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

# paese: ISO 3166-1 alpha-2 (EU = Unione europea, punto a Bruxelles sulla mappa)
FONTI = [
    {"id": "certagid", "paese": "IT", "nome": "CERT-AgID", "lingua": "it",
     "url": "https://cert-agid.gov.it/feed/", "sito": "https://cert-agid.gov.it/"},
    {"id": "csirtit", "paese": "IT", "nome": "CSIRT Italia (ACN)", "lingua": "it",
     # feed ufficiale degli avvisi del CSIRT, pubblicato dal portale ACN (verificato 2026-12-14)
     "url": "https://www.acn.gov.it/portale/feedrss/-/journal/rss/20119/723192",
     "sito": "https://www.acn.gov.it/portale/csirt-italia/alert-e-bollettini"},
    {"id": "certeu", "paese": "EU", "nome": "CERT-EU", "lingua": "en",
     "url": "https://cert.europa.eu/publications/security-advisories-rss",
     "sito": "https://cert.europa.eu/"},
    {"id": "certfr", "paese": "FR", "nome": "CERT-FR (ANSSI)", "lingua": "fr",
     "url": "https://www.cert.ssi.gouv.fr/feed/", "sito": "https://www.cert.ssi.gouv.fr/"},
    {"id": "certbund", "paese": "DE", "nome": "CERT-Bund (BSI)", "lingua": "de",
     "url": "https://wid.cert-bund.de/content/public/securityAdvisory/rss",
     "sito": "https://wid.cert-bund.de/"},
    {"id": "ncsc", "paese": "GB", "nome": "NCSC (Regno Unito)", "lingua": "en",
     "url": "https://www.ncsc.gov.uk/api/1/services/v1/all-rss-feed.xml",
     "sito": "https://www.ncsc.gov.uk/"},
    {"id": "incibe", "paese": "ES", "nome": "INCIBE-CERT", "lingua": "es",
     "url": "https://www.incibe.es/incibe-cert/alerta-temprana/avisos/feed",
     "sito": "https://www.incibe.es/incibe-cert"},
    {"id": "ccn", "paese": "ES", "nome": "CCN-CERT", "lingua": "es",
     "url": "", "sito": "https://www.ccn-cert.cni.es/", "stato": "verifica"},
    {"id": "cccs", "paese": "CA", "nome": "CCCS (Canada)", "lingua": "en",
     "url": "https://www.cyber.gc.ca/api/cccs/rss/v1/get?feed=alerts_advisories&lang=en",
     "sito": "https://www.cyber.gc.ca/"},
    {"id": "jpcert", "paese": "JP", "nome": "JPCERT/CC", "lingua": "en",
     "url": "https://www.jpcert.or.jp/english/rss/jpcert-en.rdf",
     "sito": "https://www.jpcert.or.jp/english/"},
    {"id": "cisa", "paese": "US", "nome": "CISA (avvisi)", "lingua": "en",
     "url": "", "sito": "https://www.cisa.gov/news-events/cybersecurity-advisories",
     "stato": "verifica"},
    {"id": "acsc", "paese": "AU", "nome": "ACSC (Australia)", "lingua": "en",
     "url": "https://www.cyber.gov.au/rss/alerts", "sito": "https://www.cyber.gov.au/"},
    {"id": "acscadv", "paese": "AU", "nome": "ACSC (advisory)", "lingua": "en",
     "url": "https://www.cyber.gov.au/rss/advisories", "sito": "https://www.cyber.gov.au/"},
]

# Coordinate per la mappa dei Paesi non coperti dai centroidi (UE = Bruxelles)
EXTRA_COORD = {"EU": (4.35, 50.85, "Unione europea")}

TTL = 1800                 # 30 minuti
RIPROVA = 300              # fonte giu': non riprovarla prima di 5 minuti
MAX_PER_FONTE = 60
GIORNI = 30                # si tengono gli ultimi 30 giorni

_LOCK = threading.Lock()
_CACHE = {"ts": 0, "dati": None}
_PER_FONTE = {}            # id -> {"ts", "items", "errore", "fallito"}
_EPSS = {}                 # cve -> (ts, punteggio)

_CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.I)
_IP_RE = re.compile(r"\b(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\[?\.\]?(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}\b")
_DOM_DEF_RE = re.compile(r"\b[a-z0-9][a-z0-9-]{0,62}(?:\[\.\][a-z0-9-]{1,63})+\b", re.I)
_TAG_RE = re.compile(r"<[^>]+>")

# Parole che indicano la gravita' (nelle lingue delle fonti)
_CRIT = re.compile(r"critical|critique|kritisch|cr[ií]tic[ao]|actively exploited|"
                   r"exploited in the wild|active exploitation|activement exploit|aktiv ausgenutzt|"
                   r"explotad[ao] activamente|zero[- ]day|0-day|\[alerte\]", re.I)
_INFRA = re.compile(r"critical (?:national )?infrastructure|infrastructures? critiques?|"
                    r"kritische[nr]? infrastruktur|infraestructuras? cr[ií]ticas?|"
                    r"infrastrutture critiche", re.I)
_ALTO = re.compile(r"\bhigh\b|[ée]lev[ée]|\bhoch\b|\balt[ao]\b|important|\burgent", re.I)
_BASSO = re.compile(r"\blow\b|\bfaible\b|\bniedrig\b|\bbaj[ao]\b", re.I)


def _testo(x: str, n: int = 600) -> str:
    t = html.unescape(_TAG_RE.sub(" ", x or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return t[:n] + ("…" if len(t) > n else "")


def _data(s: str) -> str:
    """Data ISO (UTC) da RFC 822 (RSS) o ISO 8601 (Atom/RDF). '' se ignota."""
    s = (s or "").strip()
    if not s:
        return ""
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return ""
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _figli(el, nome):
    """Primo figlio con quel nome locale, qualunque namespace (RSS/Atom/RDF)."""
    for c in el:
        if c.tag.rsplit("}", 1)[-1] == nome:
            return c
    return None


def _txt(el, *nomi):
    for n in nomi:
        c = _figli(el, n)
        if c is not None:
            if n == "link" and not (c.text or "").strip():
                return c.get("href") or ""
            return (c.text or "").strip()
    return ""


def analizza(xml_testo: str, fonte: dict) -> list[dict]:
    """Voci di un feed RSS 2.0, Atom o RSS 1.0 (RDF), normalizzate."""
    radice = ET.fromstring(xml_testo.encode("utf-8", "replace"))
    voci = [e for e in radice.iter() if e.tag.rsplit("}", 1)[-1] in ("item", "entry")]
    out = []
    for e in voci[:MAX_PER_FONTE]:
        titolo = _testo(_txt(e, "title"), 300)
        link = _txt(e, "link", "guid", "id")
        sintesi_raw = _txt(e, "description", "summary", "content", "encoded")
        sintesi = _testo(sintesi_raw, 900)
        quando = _data(_txt(e, "pubDate", "updated", "published", "date"))
        testo = titolo + " " + sintesi
        cve = sorted({c.upper() for c in _CVE_RE.findall(testo)})
        ips = sorted({i.replace("[.]", ".").replace("[", "").replace("]", "")
                      for i in _IP_RE.findall(sintesi_raw or "")})
        domini = sorted({d.replace("[.]", ".").lower() for d in _DOM_DEF_RE.findall(sintesi_raw or "")})
        # "critical infrastructure" & co. non dicono nulla sulla gravita'
        pulito = _INFRA.sub(" ", testo)
        if _CRIT.search(pulito) or "/alerte/" in link:
            grav = "critico"
        elif _ALTO.search(titolo):
            grav = "alto"
        elif _BASSO.search(titolo):
            grav = "basso"
        else:
            grav = "medio"
        out.append({
            "id": hashlib.sha1((fonte["id"] + link + titolo).encode()).hexdigest()[:16],
            "fonte": fonte["id"], "fonte_nome": fonte["nome"], "paese": fonte["paese"],
            "lingua": fonte["lingua"], "titolo": titolo, "link": link, "data": quando,
            "sintesi": sintesi, "cve": cve[:60], "ip": ips[:50], "domini": domini[:50],
            "gravita": grav})
    return out


def _una_fonte(f, fetch_text):
    now = time.time()
    st = _PER_FONTE.setdefault(f["id"], {"ts": 0, "items": [], "errore": "", "fallito": 0})
    if now - st["fallito"] < RIPROVA:
        return
    try:
        st["items"] = analizza(fetch_text(f["url"], timeout=30), f)
        st["ts"], st["errore"], st["fallito"] = now, "", 0
    except Exception as e:                     # noqa: BLE001
        st["errore"], st["fallito"] = str(e)[:200], now


def _epss(cves, fetch_json):
    """Punteggi EPSS (FIRST, gratuito, senza chiave), 100 CVE per richiesta,
    cache 24 ore. Errori ignorati: l'EPSS e' un di piu'."""
    now = time.time()
    manca = [c for c in cves if c not in _EPSS or now - _EPSS[c][0] > 86400]
    for i in range(0, min(len(manca), 400), 100):
        blocco = manca[i:i + 100]
        try:
            d = fetch_json("https://api.first.org/data/v1/epss?cve=" + ",".join(blocco), timeout=30)
            visti = set()
            for r in d.get("data") or []:
                _EPSS[r["cve"].upper()] = (now, float(r.get("epss") or 0))
                visti.add(r["cve"].upper())
            for c in blocco:              # CVE senza punteggio: non richiederle di nuovo
                if c not in visti:
                    _EPSS[c] = (now, None)
        except Exception:                   # noqa: BLE001
            break


def raccogli(fetch_text, fetch_json, kev_ids, forza=False) -> dict:
    """Elenco unico dei bollettini (cache TTL) + stato di ogni fonte."""
    with _LOCK:
        now = time.time()
        if not forza and _CACHE["dati"] and now - _CACHE["ts"] < TTL:
            return _CACHE["dati"]
        attive = [f for f in FONTI if f.get("url") and f.get("stato") != "verifica"]
        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(lambda f: _una_fonte(f, fetch_text), attive))
        limite = datetime.now(timezone.utc).timestamp() - GIORNI * 86400
        items = []
        for f in attive:
            for it in _PER_FONTE.get(f["id"], {}).get("items", []):
                try:
                    t = datetime.strptime(it["data"], "%Y-%m-%dT%H:%MZ").replace(
                        tzinfo=timezone.utc).timestamp() if it["data"] else now
                except ValueError:
                    t = now
                if t >= limite:
                    items.append(dict(it))
        kev = set(kev_ids or ())
        tutte = sorted({c for it in items for c in it["cve"]})
        _epss(tutte, fetch_json)
        for it in items:
            it["kev"] = [c for c in it["cve"] if c in kev]
            punti = [_EPSS[c][1] for c in it["cve"] if c in _EPSS and _EPSS[c][1] is not None]
            it["epss"] = round(max(punti), 4) if punti else None
            if it["kev"] and it["gravita"] != "critico":
                it["gravita"] = "critico"      # sfruttata davvero: conta piu' delle parole
        items.sort(key=lambda x: x["data"], reverse=True)
        fonti = []
        for f in FONTI:
            st = _PER_FONTE.get(f["id"], {})
            if f.get("stato") == "verifica" or not f.get("url"):
                stato = "verifica"
            elif st.get("errore") and not st.get("items"):
                stato = "errore"
            elif st.get("errore"):
                stato = "vecchia"             # ultima copia buona
            else:
                stato = "ok"
            fonti.append({"id": f["id"], "nome": f["nome"], "paese": f["paese"],
                          "lingua": f["lingua"], "sito": f["sito"], "stato": stato,
                          "errore": st.get("errore", ""),
                          "n": sum(1 for it in items if it["fonte"] == f["id"])})
        dati = {"aggiornato": int(now), "giorni": GIORNI, "fonti": fonti, "items": items[:600]}
        _CACHE["ts"], _CACHE["dati"] = now, dati
        return dati


_ORDINE = {"critico": 3, "alto": 2, "medio": 1, "basso": 0}
_COLORE = {"critico": "#ff3b5c", "alto": "#ff9f1c", "medio": "#00e5ff", "basso": "#8aa0ad"}


def mappa(dati: dict, centroidi: dict, giorni: int = 7) -> dict:
    """Un punto per Paese: colore = gravita' massima, raggio = numero di
    bollettini degli ultimi `giorni`. Le fonti da verificare: punto grigio."""
    limite = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(time.time() - giorni * 86400))
    per = {}
    for it in dati.get("items", []):
        if it["data"] and it["data"] < limite:
            continue
        per.setdefault(it["paese"], []).append(it)
    feats = []
    paesi = {f["paese"] for f in dati.get("fonti", [])}
    for p in sorted(paesi):
        c = EXTRA_COORD.get(p) or centroidi.get(p)
        if not c:
            continue
        lon, lat, nome = c[0], c[1], c[2] if len(c) > 2 else p
        lst = per.get(p, [])
        fonti_p = [f for f in dati["fonti"] if f["paese"] == p]
        solo_verifica = all(f["stato"] == "verifica" for f in fonti_p)
        if solo_verifica:
            colore, rows = "#5a6470", [["Stato", "fonte ufficiale da verificare"]]
        else:
            top = max((it["gravita"] for it in lst), key=lambda g: _ORDINE[g], default="basso")
            colore = _COLORE[top] if lst else "#3a5566"
            rows = [["Bollettini (%d giorni)" % giorni, len(lst)],
                    ["Critici", sum(1 for it in lst if it["gravita"] == "critico")],
                    ["Fonti", ", ".join(f["nome"] for f in fonti_p)]]
            rows += [["Ultimo", lst[0]["titolo"][:90]]] if lst else []
        feats.append({"type": "Feature",
                      "geometry": {"type": "Point", "coordinates": [lon, lat]},
                      "properties": {"t": "Bollettini CERT · " + nome, "rows": rows,
                                     "links": [[f["nome"], f["sito"]] for f in fonti_p],
                                     "c": colore, "r": 8 + min(len(lst), 30) // 2, "ring": 1,
                                     "bolp": p}})
    return {"type": "FeatureCollection", "features": feats}
