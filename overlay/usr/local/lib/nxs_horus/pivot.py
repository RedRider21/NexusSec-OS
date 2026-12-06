# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""PIVOT del grafo d'indagine (punto A2, 2026-12).

Dal nodo del grafo (dominio, IP, email, username, URL, ASN) si lancia la
ricerca successiva; il risultato torna come NUOVI NODI collegati con una
freccia che porta il nome della ricerca. Ogni risposta delle fonti e' anche
una PROVA (A1): il server apre una Raccolta attorno a `esegui()`.

Fonti di questo modulo: gratuite e SENZA chiave.
    DNS        DNS-over-HTTPS (Cloudflare), record A/AAAA/MX/NS/TXT/PTR
    crt.sh     certificati pubblici -> sottodomini
    RDAP       registro ufficiale dei domini e degli IP
    URLScan    ricerca pubblica delle scansioni di siti
    RIPEstat   prefissi annunciati da un ASN
Le fonti con chiave (gratuita o a pagamento) si aggiungono in fonti.py (A4)
e compaiono qui solo se l'utente le ha attivate.

Il modulo non importa server.py: riceve il modulo del server come `S`.
"""
import re
from urllib.parse import quote, urlsplit

_DOMAIN = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$", re.I)
_IP4 = re.compile(r"^(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USER = re.compile(r"^[A-Za-z0-9._-]{2,64}$")
_ASN = re.compile(r"^AS?\d{1,10}$", re.I)

# (id, tipo di nodo, etichetta, descrizione)
MENU = [
    ("dns", "domain", "DNS (A, MX, NS, TXT)", "indirizzi, posta e server dei nomi"),
    ("crtsh", "domain", "Certificati e sottodomini (crt.sh)", "sottodomini dai certificati pubblici"),
    ("rdap", "domain", "Proprietario (RDAP/WHOIS)", "registrar, date, nameserver"),
    ("urlscan", "domain", "URLScan: scansioni del sito", "IP, ASN e pagine viste da URLScan"),
    ("geoint", "ip", "Posizione e porte (GEOINT)", "luogo, organizzazione, porte aperte"),
    ("rdap", "ip", "Rete e proprietario (RDAP)", "rete, organizzazione, ASN"),
    ("ptr", "ip", "DNS inverso (PTR)", "nome associato all'IP"),
    ("urlscan", "ip", "URLScan: siti su questo IP", "domini visti su questo indirizzo"),
    ("email", "email", "Violazioni e Gravatar", "data breach noti e profili collegati"),
    ("dominio", "email", "Dominio dell'email", "aggiunge il dominio come nodo"),
    ("socmint", "username", "Profili social (SOCMINT)", "lo stesso nome su decine di siti"),
    ("dominio", "url", "Dominio dell'indirizzo", "aggiunge il dominio come nodo"),
    ("prefissi", "asn", "Prefissi annunciati (RIPEstat)", "le reti di questo sistema autonomo"),
]


def menu(kind, extra=None):
    out = [{"id": p, "label": lab, "desc": d, "fonte": "gratuita"} for p, k, lab, d in MENU if k == kind]
    for x in (extra or []):
        if x.get("kind") == kind:
            out.append(x)
    return out


_REGOLE = {"domain": _DOMAIN, "ip": _IP4, "email": _EMAIL, "username": _USER, "asn": _ASN,
           "url": re.compile(r"^https?://\S+$", re.I)}


def valido(kind, value):
    rx = _REGOLE.get(kind)
    return bool(rx and rx.match((value or "").strip()))


class _Esito:
    def __init__(self):
        self.nodi, self.archi, self.righe = [], [], []
        self._visti = set()

    def nodo(self, kind, value, label=None, etichetta="", extra=None):
        value = (value or "").strip().rstrip(".")
        if not value:
            return
        v = value.lower() if kind in ("domain", "email", "username", "asn") else value
        if (kind, v) in self._visti:
            return
        self._visti.add((kind, v))
        self.nodi.append({"kind": kind, "value": v, "label": label or (v.upper() if kind == "asn" else v),
                          "extra": extra or {}})
        self.archi.append({"to": kind + "|" + v.lower(), "label": etichetta})


def _doh(S, name, tipo):
    d = S._fetch("https://cloudflare-dns.com/dns-query?name=%s&type=%s" % (quote(name), tipo),
                 headers={"Accept": "application/dns-json"}, timeout=12)
    return [a.get("data", "") for a in (d.get("Answer") or []) if a.get("data")]


def esegui(kind, value, pivot, S):
    """Ritorna {"nodi":[...], "archi":[...], "testo": str} oppure {"error":...}."""
    if kind not in ("domain", "ip", "email", "username", "url", "asn"):
        return {"error": "tipo di nodo non supportato"}
    value = (value or "").strip()
    if kind == "asn":
        value = "AS" + re.sub(r"\D", "", value)
    if not valido(kind, value):
        return {"error": "valore non valido per un nodo di tipo %s" % kind}
    E = _Esito()
    try:
        if kind == "domain" and pivot == "dns":
            for ip in _doh(S, value, "A"):
                if _IP4.match(ip):
                    E.nodo("ip", ip, etichetta="DNS A")
            for ip in _doh(S, value, "AAAA"):
                E.nodo("ip", ip, etichetta="DNS AAAA")
            for mx in _doh(S, value, "MX"):
                host = mx.split()[-1].rstrip(".")
                if _DOMAIN.match(host):
                    E.nodo("domain", host, etichetta="MX")
            for ns in _doh(S, value, "NS"):
                if _DOMAIN.match(ns.rstrip(".")):
                    E.nodo("domain", ns, etichetta="NS")
            for txt in _doh(S, value, "TXT")[:12]:
                E.righe.append("TXT " + txt.strip('"'))
        elif kind == "domain" and pivot == "crtsh":
            data = None
            for tentativo in range(3):        # crt.sh va spesso in sovraccarico (502/503)
                try:
                    data = S._fetch("https://crt.sh/?q=%s&output=json" % quote("%." + value), timeout=40)
                    break
                except Exception:            # noqa: BLE001
                    if tentativo == 2:
                        raise
                    import time
                    time.sleep(3 * (tentativo + 1))
            subs = set()
            for c in data or []:
                for n in str(c.get("name_value", "")).split("\n"):
                    n = n.strip().lower().lstrip("*.")
                    if n.endswith(value) and n != value and _DOMAIN.match(n):
                        subs.add(n)
            for n in sorted(subs)[:60]:
                E.nodo("domain", n, etichetta="certificato")
            E.righe.append("%d certificati, %d sottodomini" % (len(data or []), len(subs)))
        elif kind == "domain" and pivot == "rdap":
            d = S._enrich_domain(value)
            r = d.get("rdap") or {}
            if r.get("registrar"):
                E.nodo("org", r["registrar"], etichetta="registrar")
            for ns in r.get("nameservers") or []:
                E.nodo("domain", ns, etichetta="NS (RDAP)")
            for k in ("registration", "expiration", "last changed"):
                if r.get(k):
                    E.righe.append("%s: %s" % (k, r[k]))
        elif pivot == "urlscan" and kind in ("domain", "ip"):
            q = ("domain:" if kind == "domain" else "ip:") + value
            d = S._fetch("https://urlscan.io/api/v1/search/?q=%s&size=40" % quote(q), timeout=20)
            for x in (d.get("results") or [])[:40]:
                pg = x.get("page") or {}
                if kind == "domain" and pg.get("ip"):
                    E.nodo("ip", pg["ip"], etichetta="URLScan")
                if kind == "ip" and pg.get("domain"):
                    E.nodo("domain", pg["domain"], etichetta="URLScan")
                if pg.get("asn"):
                    E.nodo("asn", pg["asn"], etichetta="ASN (URLScan)")
            E.righe.append("%d scansioni pubbliche" % len(d.get("results") or []))
        elif kind == "ip" and pivot == "geoint":
            g = S._geoint(value)
            if g.get("lat") is not None:
                luogo = ", ".join(x for x in (g.get("city"), g.get("country")) if x)
                E.nodo("place", "%.3f,%.3f" % (g["lat"], g["lon"]), label=luogo or None,
                       etichetta="posizione", extra={"lat": g["lat"], "lon": g["lon"]})
            if g.get("org"):
                E.nodo("org", g["org"], etichetta="organizzazione")
            if g.get("asn"):
                E.nodo("asn", "AS%s" % g["asn"], etichetta="ASN")
            for h in g.get("hostnames") or []:
                E.nodo("domain", h, etichetta="hostname")
            if g.get("ports"):
                E.nodo("port", ", ".join(str(p) for p in g["ports"][:20]), etichetta="porte aperte")
            if g.get("vulns"):
                E.righe.append("CVE: " + ", ".join(g["vulns"][:20]))
        elif kind == "ip" and pivot == "rdap":
            d = S._enrich_ip(value)
            if d.get("org"):
                E.nodo("org", d["org"], etichetta="organizzazione")
            if d.get("asn"):
                E.nodo("asn", str(d["asn"]).split()[0], etichetta="ASN")
            rd = d.get("rdap") or {}
            if rd.get("range"):
                E.righe.append("rete: " + str(rd["range"]))
        elif kind == "ip" and pivot == "ptr":
            arpa = ".".join(reversed(value.split("."))) + ".in-addr.arpa"
            for n in _doh(S, arpa, "PTR"):
                E.nodo("domain", n, etichetta="PTR")
        elif kind == "email" and pivot == "email":
            d = S._email_intel(value)
            for b in d.get("breaches") or []:
                E.righe.append("violazione: " + str(b))
            g = d.get("gravatar") or {}
            if g.get("username"):
                E.nodo("username", g["username"], etichetta="Gravatar")
            for a in g.get("accounts") or []:
                if a.get("url"):
                    E.nodo("url", a["url"], label=(a.get("name") or "") + " " + a["url"], etichetta="account collegato")
        elif kind == "email" and pivot == "dominio":
            E.nodo("domain", value.split("@", 1)[1], etichetta="dominio dell'email")
        elif kind == "url" and pivot == "dominio":
            host = (urlsplit(value).hostname or "").lower()
            if _IP4.match(host):
                E.nodo("ip", host, etichetta="host")
            elif _DOMAIN.match(host):
                E.nodo("domain", host, etichetta="host")
        elif kind == "username" and pivot == "socmint":
            d = S._socmint(value)
            for r in d.get("results") or []:
                if r.get("found") is True:
                    E.nodo("url", r["url"], label="%s: %s" % (r["site"], value), etichetta=r["site"])
            E.righe.append("%d siti controllati, %d profili" % (d.get("checked", 0), d.get("found_count", 0)))
        elif kind == "asn" and pivot == "prefissi":
            d = S._fetch("https://stat.ripe.net/data/announced-prefixes/data.json?resource=%s" % value, timeout=20)
            pref = [p.get("prefix") for p in ((d.get("data") or {}).get("prefixes") or []) if p.get("prefix")]
            for p in pref[:30]:
                E.nodo("net", p, etichetta="prefisso")
            E.righe.append("%d prefissi annunciati" % len(pref))
        else:
            ext = getattr(S, "PIVOT_EXTRA", None)
            if ext is None:
                return {"error": "ricerca non disponibile per questo nodo"}
            r = ext(kind, value, pivot, E)
            if r:
                return r
    except Exception as e:                   # noqa: BLE001
        m = str(e)
        if "401" in m or "403" in m:
            return {"error": "la chiave è stata rifiutata dal servizio: controllala nel Centro di Controllo → Canali dati di HORUS"}
        if "429" in m:
            return {"error": "limite di richieste del servizio raggiunto: riprova più tardi"}
        return {"error": "la fonte non ha risposto: %s" % m[:200]}
    testo = "\n".join(["%s (%s) <- %s" % (n["label"], n["kind"], a["label"]) for n, a in zip(E.nodi, E.archi)] + E.righe)
    return {"nodi": E.nodi, "archi": E.archi, "righe": E.righe, "testo": testo or "nessun risultato"}
