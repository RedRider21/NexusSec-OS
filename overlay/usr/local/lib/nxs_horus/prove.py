# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""PROVE DIFENDIBILI di HORUS (punto A1, 2026-12).

Ogni voce del fascicolo puo' portarsi dietro le sue PROVE: la risposta
ORIGINALE della fonte cosi' come e' arrivata (byte per byte), con:

    fonte          URL interrogato (o comando eseguito, o file caricato)
    recuperata     ora UTC del recupero
    uscita         da dove e' partita la richiesta (Tor o IP diretto)
    http           stato e intestazioni della risposta
    sha256         impronta del file originale
    anello         posizione nella CATENA DI CUSTODIA

La catena di custodia (`prove/catena.jsonl`) e' un registro solo-aggiunta:
ogni anello contiene l'hash del precedente, quindi togliere o cambiare una
riga rompe tutti quelli dopo. `verifica()` ricalcola le impronte dei file e la
catena: se un file e' stato cambiato anche di un byte la prova risulta
ALTERATA.

Come si raccolgono: il server apre una `Raccolta` attorno a un'operazione
(GEOINT, ricognizione, SOCMINT...). Le funzioni di rete chiamano `http()`,
che registra la risposta SOLO se una raccolta e' aperta in quel thread. Le
prove restano in memoria (in sospeso) finche' l'analista non mette la voce
nel fascicolo: allora `conferma()` le scrive su disco e le aggancia alla
catena. Cosi' non si riempie il disco con ogni ricerca fatta per prova.

Marca temporale (facoltativa, spenta di serie): l'impronta (solo quella,
mai il contenuto) va a un ente RFC 3161 (FreeTSA) che firma "questa impronta
esisteva a quest'ora". Serve `openssl`.

Tutto sta in ~/NexusSec-loot/horus/prove/ (stessa cartella dei fascicoli).
"""
import base64
import hashlib
import html
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
import zipfile
from collections import OrderedDict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

LOOT = Path.home() / "NexusSec-loot" / "horus"
DIR = LOOT / "prove"
CATENA = DIR / "catena.jsonl"
CONF = Path.home() / ".config" / "nxs" / "horus-prove.json"
TSA_URL = "https://freetsa.org/tsr"
VERSIONE = "HORUS prove 1"

DEFAULT = {"originali": True, "marca": False, "autocattura": False}

_tl = threading.local()
_LOCK = threading.RLock()
_PENDING = OrderedDict()          # id -> (meta, dati)
_PENDING_MAX = 64 * 1024 * 1024   # 64 MB in memoria al massimo
_PENDING_TTL = 3 * 3600           # 3 ore
VIA = None                        # funzione del server: "Tor" / "IP diretto"
SNAPSHOT = None                   # funzione dell'app: url -> PNG (bytes) o None


# --------------------------------------------------------------------------
# impostazioni
# --------------------------------------------------------------------------
def impostazioni():
    d = dict(DEFAULT)
    try:
        d.update({k: bool(v) for k, v in json.loads(CONF.read_text()).items() if k in DEFAULT})
    except (OSError, ValueError):
        pass
    return d


def salva_impostazioni(body):
    d = impostazioni()
    for k in DEFAULT:
        if k in body:
            d[k] = bool(body[k])
    CONF.parent.mkdir(parents=True, exist_ok=True)
    CONF.write_text(json.dumps(d, indent=1))
    return d


# --------------------------------------------------------------------------
# raccolta (per thread)
# --------------------------------------------------------------------------
class Raccolta:
    """`with Raccolta() as r:` ... le risposte di rete fatte nel blocco (nello
    stesso thread) diventano prove in sospeso; `r.ids` le elenca."""

    def __init__(self, tipo=""):
        self.tipo = tipo
        self.ids = []
        self.lock = threading.Lock()

    def __enter__(self):
        st = getattr(_tl, "stack", None)
        if st is None:
            st = _tl.stack = []
        st.append(self)
        return self

    def __exit__(self, *a):
        st = getattr(_tl, "stack", [])
        if st and st[-1] is self:
            st.pop()
        return False

    def add(self, pid):
        with self.lock:
            self.ids.append(pid)


def corrente():
    st = getattr(_tl, "stack", None)
    return st[-1] if st else None


class usa:
    """Porta una raccolta dentro un thread di lavoro (ThreadPoolExecutor)."""

    def __init__(self, rac):
        self.rac = rac

    def __enter__(self):
        if self.rac is not None:
            self.rac.__enter__()
        return self.rac

    def __exit__(self, *a):
        if self.rac is not None:
            self.rac.__exit__(*a)
        return False


def _utc(ts=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts if ts is not None else time.time()))


def _nuovo_id():
    return "P" + time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + "-" + secrets.token_hex(3)


_ID_RE = re.compile(r"^P\d{8}-\d{6}-[0-9a-f]{6}$")


def id_valido(pid):
    return bool(_ID_RE.match(pid or ""))


def _via():
    try:
        return VIA() if VIA else "IP diretto"
    except Exception:                    # noqa: BLE001
        return "?"


_EXT = (("json", ".json"), ("html", ".html"), ("xml", ".xml"), ("png", ".png"),
        ("jpeg", ".jpg"), ("jpg", ".jpg"), ("csv", ".csv"), ("warc", ".warc"),
        ("text", ".txt"))


def _ext(ctype):
    c = (ctype or "").lower()
    for k, e in _EXT:
        if k in c:
            return e
    return ".bin"


_HDR_KEEP = ("content-type", "content-length", "date", "server", "last-modified",
             "etag", "location", "x-cache", "cf-ray", "via", "age", "expires",
             "content-language", "x-powered-by")


def _pulisci_hdr(headers):
    out = {}
    try:
        items = headers.items()
    except AttributeError:
        items = (headers or {}).items()
    for k, v in items:
        if k.lower() in _HDR_KEEP:
            out[k] = v
    return out


def _gc():
    now = time.time()
    tot = 0
    for pid in list(_PENDING):
        m, d = _PENDING[pid]
        if now - m["_t"] > _PENDING_TTL:
            del _PENDING[pid]
    for pid in reversed(list(_PENDING)):
        tot += len(_PENDING[pid][1])
        if tot > _PENDING_MAX:
            del _PENDING[pid]


def registra(tipo, fonte, dati, ctype="", status=None, headers=None, nota="",
             rac=None, forza=False):
    """Crea una prova in sospeso e la aggiunge alla raccolta. Ritorna l'id (o
    None se non c'e' raccolta e non e' forzata, o se le prove sono spente)."""
    rac = rac or corrente()
    if rac is None and not forza:
        return None
    if not impostazioni()["originali"]:
        return None
    if isinstance(dati, str):
        dati = dati.encode("utf-8")
    dati = dati or b""
    pid = _nuovo_id()
    meta = {
        "id": pid, "tipo": tipo, "fonte": fonte, "recuperata": _utc(),
        "uscita": _via(), "content_type": ctype or "", "byte": len(dati),
        "sha256": hashlib.sha256(dati).hexdigest(), "strumento": VERSIONE,
        "_t": time.time(),
    }
    if status is not None:
        meta["http"] = status
    if headers:
        meta["intestazioni"] = _pulisci_hdr(headers)
    if nota:
        meta["nota"] = nota
    with _LOCK:
        _PENDING[pid] = (meta, dati)
        _gc()
    if rac is not None:
        rac.add(pid)
    return pid


def http(url, status, headers, dati):
    """Agganciato a _fetch/_fetch_text/_http_text del server: costa zero se
    non c'e' una raccolta aperta."""
    if corrente() is None:
        return None
    ct = ""
    try:
        ct = headers.get("Content-Type", "") if headers else ""
    except Exception:                    # noqa: BLE001
        pass
    return registra("http", url, dati, ct, status, headers)


# --------------------------------------------------------------------------
# conferma su disco + catena di custodia
# --------------------------------------------------------------------------
def _anello_hash(rec):
    base = {k: rec[k] for k in ("n", "id", "sha256", "utc", "prev")}
    return hashlib.sha256(json.dumps(base, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _ultimo_anello():
    try:
        with open(CATENA, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 4096))
            righe = f.read().decode("utf-8", "replace").strip().splitlines()
        return json.loads(righe[-1]) if righe else None
    except (OSError, ValueError, IndexError):
        return None


def _scrivi(meta, dati, caso=""):
    DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(DIR, 0o700)
    except OSError:
        pass
    nome = meta["id"] + "-originale" + _ext(meta.get("content_type"))
    p = DIR / nome
    with open(p, "wb") as f:
        f.write(dati)
    os.chmod(p, 0o400)                   # sola lettura: un'alterazione e' voluta, non un incidente
    ult = _ultimo_anello()
    rec = {"n": (ult["n"] + 1) if ult else 1, "id": meta["id"], "sha256": meta["sha256"],
           "utc": _utc(), "prev": ult["hash"] if ult else "0" * 64}
    rec["hash"] = _anello_hash(rec)
    with open(CATENA, "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    m = {k: v for k, v in meta.items() if not k.startswith("_")}
    m.update({"file": nome, "anello": rec["n"], "anello_hash": rec["hash"],
              "prev": rec["prev"], "confermata": rec["utc"]})
    if caso:
        m["caso"] = caso
    (DIR / (meta["id"] + ".json")).write_text(json.dumps(m, indent=1, ensure_ascii=False))
    return m


def conferma(ids, caso=""):
    """Scrive su disco le prove in sospeso (idempotente: una gia' scritta
    viene solo riletta). Ritorna i riassunti per il fascicolo."""
    out = []
    nuove = []
    for pid in ids or []:
        if not id_valido(pid):
            continue
        with _LOCK:
            m = leggi(pid)
            if m is None:
                pend = _PENDING.pop(pid, None)
                if pend is None:
                    continue
                m = _scrivi(pend[0], pend[1], caso)
                nuove.append(pid)
        out.append(riassunto(m))
    if nuove and impostazioni()["marca"]:
        threading.Thread(target=lambda: [marca(p) for p in nuove], daemon=True).start()
    return out


def riassunto(m):
    return {"id": m["id"], "tipo": m.get("tipo"), "fonte": m.get("fonte"),
            "recuperata": m.get("recuperata"), "uscita": m.get("uscita"),
            "sha256": m.get("sha256"), "byte": m.get("byte"), "anello": m.get("anello"),
            "http": m.get("http"), "content_type": m.get("content_type"),
            "marca": bool(m.get("marca")), "nota": m.get("nota", "")}


def leggi(pid):
    if not id_valido(pid):
        return None
    try:
        return json.loads((DIR / (pid + ".json")).read_text())
    except (OSError, ValueError):
        return None


def percorso_file(pid):
    m = leggi(pid)
    if not m:
        return None, None
    p = (DIR / os.path.basename(m.get("file", ""))).resolve()
    if p.parent != DIR.resolve() or not p.is_file():
        return None, m
    return p, m


def _catena():
    try:
        with open(CATENA) as f:
            return [json.loads(r) for r in f if r.strip()]
    except (OSError, ValueError):
        return []


def verifica_catena():
    """Ricalcola ogni anello. Ritorna {ok, anelli, rotto_a, motivo}."""
    righe = _catena()
    prev = "0" * 64
    for i, r in enumerate(righe, 1):
        if r.get("n") != i or r.get("prev") != prev or _anello_hash(r) != r.get("hash"):
            return {"ok": False, "anelli": len(righe), "rotto_a": i,
                    "motivo": "anello %d modificato, tolto o fuori posto" % i}
        prev = r["hash"]
    return {"ok": True, "anelli": len(righe), "rotto_a": None, "motivo": ""}


def verifica(pid, catena=None):
    """Stato di una prova: integra / alterata / mancante."""
    p, m = percorso_file(pid)
    if m is None:
        return {"id": pid, "stato": "mancante", "motivo": "scheda della prova non trovata"}
    res = {"id": pid, "verificata": _utc(), "sha256": m.get("sha256")}
    if p is None:
        res.update(stato="mancante", motivo="file originale non trovato")
        return res
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    res["sha256_ora"] = h
    if h != m.get("sha256"):
        res.update(stato="alterata", motivo="l'impronta del file non coincide piu' con quella registrata")
        return res
    righe = catena if catena is not None else _catena()
    anello = next((r for r in righe if r.get("id") == pid), None)
    if not anello or anello.get("sha256") != h or anello.get("hash") != m.get("anello_hash"):
        res.update(stato="alterata", motivo="la catena di custodia non conferma questa prova")
        return res
    res["stato"] = "integra"
    res["anello"] = anello.get("n")
    if m.get("marca"):
        res["marca"] = m["marca"]
    return res


def verifica_tutte(ids):
    righe = _catena()
    cat = verifica_catena()
    return {"catena": cat, "prove": [verifica(p, righe) for p in ids if id_valido(p)]}


# --------------------------------------------------------------------------
# marca temporale RFC 3161 (facoltativa)
# --------------------------------------------------------------------------
def _openssl():
    for p in ("/usr/bin/openssl", "/bin/openssl", "/usr/local/bin/openssl"):
        if os.path.exists(p):
            return p
    return None


def marca(pid, post=None):
    """Chiede la marca temporale per l'impronta della prova. `post(url, dati,
    headers)` -> bytes (il server passa la sua funzione, che usa Tor se
    attivo). Ritorna il dizionario della marca o {"error":...}."""
    p, m = percorso_file(pid)
    ossl = _openssl()
    if not p or not ossl:
        return {"error": "openssl o file mancante"}
    post = post or POST
    if post is None:
        return {"error": "rete non disponibile"}
    with tempfile.TemporaryDirectory() as td:
        tsq = os.path.join(td, "q.tsq")
        r = subprocess.run([ossl, "ts", "-query", "-data", str(p), "-sha256", "-cert",
                            "-out", tsq], capture_output=True, timeout=20)
        if r.returncode != 0:
            return {"error": "openssl ts -query: " + r.stderr.decode(errors="replace")[:200]}
        try:
            tsr = post(TSA_URL, open(tsq, "rb").read(),
                       {"Content-Type": "application/timestamp-query"})
        except Exception as e:           # noqa: BLE001
            return {"error": "ente di marca temporale: %s" % e}
        tsrp = DIR / (pid + ".tsr")
        with open(tsrp, "wb") as f:
            f.write(tsr)
        txt = subprocess.run([ossl, "ts", "-reply", "-in", str(tsrp), "-text"],
                             capture_output=True, timeout=20).stdout.decode(errors="replace")
    ora = re.search(r"Time stamp:\s*(.+)", txt)
    stato = re.search(r"Status:\s*(.+)", txt)
    imp = re.search(r"Message data:\s*\n((?:\s+[0-9a-f]{4} - .+\n)+)", txt)
    hexa = ""
    if imp:
        for riga in imp.group(1).splitlines():
            parti = riga.split(" - ", 1)[1] if " - " in riga else ""
            hexa += "".join(x for x in re.split(r"[\s-]+", parti[:48]) if re.fullmatch(r"[0-9a-f]{2}", x))
    mt = {"ente": "FreeTSA (RFC 3161)", "url": TSA_URL, "file": tsrp.name,
          "ora": (ora.group(1).strip() if ora else ""),
          "stato": (stato.group(1).strip() if stato else ""),
          "impronta_ok": hexa == m["sha256"]}
    m["marca"] = mt
    (DIR / (pid + ".json")).write_text(json.dumps(m, indent=1, ensure_ascii=False))
    return mt


POST = None                         # funzione del server per POST binari


# --------------------------------------------------------------------------
# cattura completa di una pagina web (HTML + WARC + intestazioni + testo +
# risorse + schermata)
# --------------------------------------------------------------------------
class _Testo(HTMLParser):
    SALTA = {"script", "style", "noscript", "template", "svg"}
    BLOCCO = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section",
              "article", "header", "footer", "td", "th", "title"}
    RISORSE = {"img": "src", "script": "src", "link": "href", "iframe": "src",
               "source": "src", "video": "src", "audio": "src", "a": "href", "form": "action"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.out = []
        self.salta = 0
        self.risorse = []
        self.titolo = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SALTA:
            self.salta += 1
        if tag in self.BLOCCO:
            self.out.append("\n")
        if tag == "title":
            self._in_title = True
        a = self.RISORSE.get(tag)
        if a:
            for k, v in attrs:
                if k == a and v and not v.startswith(("data:", "javascript:", "#", "mailto:")):
                    self.risorse.append({"tag": tag, "url": urljoin(self.base, v)})

    def handle_endtag(self, tag):
        if tag in self.SALTA and self.salta:
            self.salta -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, d):
        if self._in_title:
            self.titolo += d
        if not self.salta:
            self.out.append(d)

    def testo(self):
        t = "".join(self.out)
        t = re.sub(r"[ \t\r\f\v]+", " ", t)
        return re.sub(r"\n\s*\n+", "\n\n", t).strip()


def _warc_record(tipo, uri, blocco, ctype, extra=None, data_utc=None):
    rid = "<urn:uuid:%s>" % _uuid()
    h = ["WARC/1.1", "WARC-Type: " + tipo, "WARC-Record-ID: " + rid,
         "WARC-Date: " + (data_utc or _utc())]
    if uri:
        h.append("WARC-Target-URI: " + uri)
    h.append("WARC-Block-Digest: sha1:" + base64.b32encode(hashlib.sha1(blocco).digest()).decode())
    for k, v in (extra or {}).items():
        h.append("%s: %s" % (k, v))
    h += ["Content-Type: " + ctype, "Content-Length: %d" % len(blocco)]
    return ("\r\n".join(h) + "\r\n\r\n").encode() + blocco + b"\r\n\r\n", rid


def _uuid():
    b = bytearray(secrets.token_bytes(16))
    b[6] = (b[6] & 0x0F) | 0x40
    b[8] = (b[8] & 0x3F) | 0x80
    x = b.hex()
    return "%s-%s-%s-%s-%s" % (x[:8], x[8:12], x[12:16], x[16:20], x[20:])


def warc(url, metodo_richiesta, intest_richiesta, status, reason, intest_risposta, corpo, data_utc):
    info = ("software: %s (NexusSec OS)\r\nformat: WARC File Format 1.1\r\n"
            "conformsTo: http://iipc.github.io/warc-specifications/specifications/warc-format/warc-1.1/\r\n"
            % VERSIONE).encode()
    r0, _ = _warc_record("warcinfo", "", info, "application/warc-fields", data_utc=data_utc)
    req = "%s %s HTTP/1.1\r\n" % (metodo_richiesta, _path_of(url))
    req += "".join("%s: %s\r\n" % (k, v) for k, v in intest_richiesta.items()) + "\r\n"
    r1, rid1 = _warc_record("request", url, req.encode(), "application/http;msgtype=request",
                            data_utc=data_utc)
    resp = "HTTP/1.1 %d %s\r\n" % (status, reason or "")
    resp += "".join("%s: %s\r\n" % (k, v) for k, v in intest_risposta) + "\r\n"
    blocco = resp.encode("latin-1", "replace") + corpo
    payload = "sha1:" + base64.b32encode(hashlib.sha1(corpo).digest()).decode()
    r2, _ = _warc_record("response", url, blocco, "application/http;msgtype=response",
                         {"WARC-Concurrent-To": rid1, "WARC-Payload-Digest": payload},
                         data_utc=data_utc)
    return r0 + r1 + r2


def _path_of(url):
    from urllib.parse import urlsplit
    s = urlsplit(url)
    return (s.path or "/") + (("?" + s.query) if s.query else "")


def cattura_pagina(url, apri, caso=""):
    """Cattura completa. `apri(url)` (dal server) -> dict con status, reason,
    headers (lista di coppie), corpo (bytes), richiesta (dict intestazioni),
    finale (URL dopo i reindirizzamenti), cert (dict o None).
    Ritorna {"prove": [...riassunti], "titolo", "server", "cert", ...}."""
    if not re.match(r"^https?://[^\s/$.?#].[^\s]*$", url or "", re.I):
        return {"error": "indirizzo non valido (serve http:// o https://)"}
    quando = _utc()
    try:
        r = apri(url)
    except Exception as e:               # noqa: BLE001
        return {"error": "pagina non raggiungibile: %s" % e}
    corpo = r["corpo"]
    finale = r.get("finale") or url
    hdr = r["headers"]
    ctype = next((v for k, v in hdr if k.lower() == "content-type"), "text/html")
    rac = Raccolta("cattura")
    nota = "cattura completa di %s" % finale
    ids = []
    ids.append(registra("pagina-html", finale, corpo, ctype, r["status"], dict(hdr), nota, rac=rac, forza=True))
    w = warc(finale, "GET", r.get("richiesta") or {}, r["status"], r.get("reason", ""), hdr, corpo, quando)
    ids.append(registra("pagina-warc", finale, w, "application/warc", r["status"], None, nota, rac=rac, forza=True))
    hdr_txt = "HTTP %d %s\n%s\n" % (r["status"], r.get("reason", ""),
                                    "\n".join("%s: %s" % kv for kv in hdr))
    if r.get("cert"):
        hdr_txt += "\n# certificato TLS\n" + json.dumps(r["cert"], indent=1, ensure_ascii=False) + "\n"
    ids.append(registra("pagina-intestazioni", finale, hdr_txt, "text/plain; intestazioni", r["status"], None, nota, rac=rac, forza=True))
    titolo = ""
    risorse = []
    if "html" in ctype.lower():
        enc = "utf-8"
        mm = re.search(r"charset=([\w-]+)", ctype, re.I)
        if mm:
            enc = mm.group(1)
        try:
            src = corpo.decode(enc, "replace")
        except LookupError:
            src = corpo.decode("utf-8", "replace")
        tp = _Testo(finale)
        try:
            tp.feed(src)
        except Exception:                # noqa: BLE001
            pass
        titolo = html.unescape(tp.titolo.strip())[:300]
        ids.append(registra("pagina-testo", finale, tp.testo(), "text/plain; testo", None, None, nota, rac=rac, forza=True))
        visti = set()
        for x in tp.risorse:
            if x["url"] not in visti:
                visti.add(x["url"])
                risorse.append(x)
        ids.append(registra("pagina-risorse", finale, json.dumps(risorse, indent=1, ensure_ascii=False),
                            "application/json; risorse", None, None, nota, rac=rac, forza=True))
    png = None
    if SNAPSHOT is not None:
        try:
            png = SNAPSHOT(finale)
        except Exception:                # noqa: BLE001
            png = None
    if png:
        ids.append(registra("pagina-schermata", finale, png, "image/png", None, None,
                            nota + " (schermata dell'intera pagina)", rac=rac, forza=True))
    riass = conferma([i for i in ids if i], caso)
    server_ = next((v for k, v in hdr if k.lower() == "server"), "")
    return {"url": url, "finale": finale, "titolo": titolo, "status": r["status"],
            "server": server_, "cert": r.get("cert"), "uscita": _via(), "quando": quando,
            "prove": riass, "risorse": len(risorse), "schermata": bool(png)}


# --------------------------------------------------------------------------
# pacchetto prove (ZIP verificabile anche senza HORUS)
# --------------------------------------------------------------------------
LEGGIMI = """PACCHETTO PROVE - {titolo}
Generato da HORUS (NexusSec OS) il {quando} UTC.

Contenuto
  prove/            i file ORIGINALI cosi' come sono arrivati dalle fonti
                    + una scheda .json per ciascuno (fonte, ora UTC, uscita
                    Tor o IP diretto, stato HTTP, impronta SHA-256, anello)
  catena.jsonl      catena di custodia completa (ogni anello contiene
                    l'hash del precedente)
  SHA256SUMS        impronte di tutti i file del pacchetto
  verifica.py       verifica autonoma (Python 3, nessuna libreria esterna)
{extra}
Come verificare (senza HORUS)
  1) impronte:  sha256sum -c SHA256SUMS
  2) catena:    python3 verifica.py
  3) marca temporale (se presente, file .tsr):
     openssl ts -verify -data prove/<file> -in prove/<id>.tsr \\
         -CAfile cacert.pem -untrusted tsa.crt
     (cacert.pem e tsa.crt si scaricano da https://freetsa.org)

Se un solo byte di un file e' stato cambiato, il punto 1 segnala FAILED e
il punto 2 indica la prova alterata.

----------------------------------------------------------------------------
EVIDENCE PACKAGE - verify with: sha256sum -c SHA256SUMS ; python3 verifica.py
"""

VERIFICA_PY = r'''#!/usr/bin/env python3
"""Verifica il pacchetto prove di HORUS: impronte e catena di custodia."""
import hashlib, json, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
ok = True
prev = "0" * 64
anelli = {}
for i, riga in enumerate(open("catena.jsonl"), 1):
    r = json.loads(riga)
    base = {k: r[k] for k in ("n", "id", "sha256", "utc", "prev")}
    h = hashlib.sha256(json.dumps(base, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if r["n"] != i or r["prev"] != prev or h != r["hash"]:
        print("CATENA ROTTA all'anello", i); ok = False; break
    prev = r["hash"]; anelli[r["id"]] = r
import re
for f in sorted(os.listdir("prove")):
    if not re.fullmatch(r"P\d{8}-\d{6}-[0-9a-f]{6}\.json", f):
        continue
    m = json.load(open(os.path.join("prove", f)))
    try:
        h = hashlib.sha256(open(os.path.join("prove", m["file"]), "rb").read()).hexdigest()
    except OSError:
        print("MANCANTE ", m["id"]); ok = False; continue
    a = anelli.get(m["id"])
    stato = "INTEGRA " if (h == m["sha256"] and a and a["sha256"] == h) else "ALTERATA"
    if stato != "INTEGRA ":
        ok = False
    print(stato, m["id"], m.get("recuperata", ""), m.get("fonte", "")[:70])
print("\nRISULTATO:", "tutte le prove sono integre" if ok else "ATTENZIONE: qualcosa non torna")
sys.exit(0 if ok else 1)
'''


def pacchetto(ids, titolo="", case_id="", allegati=None):
    """Crea ~/NexusSec-loot/horus/<case>-prove-<data>.zip. `allegati` = lista
    di Path (rapporto HTML/JSON del fascicolo) da includere. Ritorna il nome."""
    ids = [p for p in ids if id_valido(p) and leggi(p)]
    if not ids:
        return None, "nessuna prova salvata in questo fascicolo"
    base = re.sub(r"[^A-Za-z0-9_-]", "", case_id or "") or "fascicolo"
    nome = "%s-prove-%s.zip" % (base, time.strftime("%Y%m%d-%H%M%S"))
    LOOT.mkdir(parents=True, exist_ok=True)
    somme = []
    extra = ""
    with zipfile.ZipFile(LOOT / nome, "w", zipfile.ZIP_DEFLATED) as z:
        def metti(arc, dati):
            z.writestr(arc, dati)
            somme.append("%s  %s" % (hashlib.sha256(dati).hexdigest(), arc))
        for pid in ids:
            p, m = percorso_file(pid)
            if p:
                metti("prove/" + p.name, p.read_bytes())
            metti("prove/%s.json" % pid, json.dumps(m, indent=1, ensure_ascii=False).encode())
            tsr = DIR / (pid + ".tsr")
            if tsr.is_file():
                metti("prove/" + tsr.name, tsr.read_bytes())
        try:
            metti("catena.jsonl", CATENA.read_bytes())
        except OSError:
            pass
        for a in allegati or []:
            try:
                metti("fascicolo/" + a.name, a.read_bytes())
                extra += "  fascicolo/%s\n" % a.name
            except OSError:
                pass
        if extra:
            extra = "  fascicolo/         il rapporto del fascicolo\n" + extra
        metti("verifica.py", VERIFICA_PY.encode())
        metti("LEGGIMI.txt", LEGGIMI.format(titolo=titolo or "fascicolo", quando=_utc(),
                                            extra=extra).encode())
        z.writestr("SHA256SUMS", "\n".join(somme) + "\n")
    return nome, None
