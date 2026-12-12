# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Presidio NIS2 - sorveglianza del perimetro esposto su Internet.

Fonti pubbliche e senza chiave, solo letture:
  - DNS via DNS-over-HTTPS (Cloudflare): A, MX, SPF, DMARC;
  - crt.sh: sottodomini dai certificati pubblici (Certificate Transparency);
  - Shodan InternetDB: porte e vulnerabilita' note degli indirizzi pubblici;
  - catalogo CISA KEV: quali di quelle vulnerabilita' sono sfruttate davvero;
  - domini simili (errori di battitura, lettere scambiate, altre estensioni):
    si chiede SOLO al DNS se esistono, non si visita nulla.

Al primo giro si memorizza lo stato e NON si segnala nulla come "nuovo" (come
le sorveglianze della sala di HORUS); dai giri successivi ogni differenza e'
una novita'.
"""
from __future__ import annotations

import ipaddress
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from nxs_presidio import model
from nxs_presidio.rete import scadenza_certificato

UA = "NexusSec-Presidio/1.0 (+https://github.com/RedRider21/NexusSec-OS)"
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
ESPOSTE = {21: "ftp", 23: "telnet", 445: "smb", 3389: "rdp", 5900: "vnc", 1433: "mssql",
           3306: "mysql", 5432: "postgres", 6379: "redis", 9200: "elastic", 27017: "mongodb"}
URGENTI = {23, 445, 3389, 5900, 6379, 9200, 27017}
TLD_SIMILI = ("com", "net", "org", "eu", "info", "it", "biz", "online", "site", "co")


def _get(url, headers=None, timeout=20):
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def dns(nome, tipo):
    """Risposte DNS (stringhe). [] se non esiste; eccezione se il servizio non risponde."""
    d = _get("https://cloudflare-dns.com/dns-query?name=%s&type=%s" % (urllib.parse.quote(nome), tipo),
             {"Accept": "application/dns-json"}, timeout=12)
    return [a.get("data", "").strip('"') for a in (d.get("Answer") or []) if a.get("data")]


def _txt(nome):
    # I TXT lunghi arrivano spezzati in pezzi "..." "...": si riuniscono.
    return [re.sub(r'"\s*"', "", t) for t in dns(nome, "TXT")]


def sottodomini(dominio):
    for _t in range(3):                       # crt.sh va spesso in sovraccarico (502/503)
        try:
            dati = _get("https://crt.sh/?q=%s&output=json" % urllib.parse.quote("%." + dominio), timeout=45)
            break
        except Exception:                     # noqa: BLE001
            time.sleep(3)
    else:
        return None
    nomi = set()
    for c in dati:
        for n in (c.get("name_value") or "").split("\n"):
            n = n.strip().lower().lstrip("*.")
            if n.endswith("." + dominio) and re.fullmatch(r"[a-z0-9.-]+", n):
                nomi.add(n)
    return sorted(nomi)


def _kev_ids():
    p = model.BASE / "kev-ids.json"
    try:
        d = json.loads(p.read_text())
        if time.time() - d["ts"] < 86400:
            return set(d["ids"])
    except (OSError, ValueError, KeyError):
        pass
    try:
        ids = [v["cveID"] for v in _get(KEV_URL, timeout=40).get("vulnerabilities", [])]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"ts": time.time(), "ids": ids}))
        return set(ids)
    except Exception:                         # noqa: BLE001
        return set()


def simili(dominio):
    """Varianti plausibili del nome (stessa idea di dnstwist, in piccolo)."""
    if "." not in dominio:
        return []
    nome, tld = dominio.split(".", 1)
    v = set()
    for i in range(len(nome)):
        v.add(nome[:i] + nome[i + 1:])                       # lettera mancante
        v.add(nome[:i] + nome[i] + nome[i:])                 # lettera doppia
        if i < len(nome) - 1:
            v.add(nome[:i] + nome[i + 1] + nome[i] + nome[i + 2:])   # scambio
    for a, b in (("o", "0"), ("l", "1"), ("i", "1"), ("i", "l"), ("m", "rn"), ("rn", "m"),
                 ("e", "3"), ("a", "4"), ("-", ""), ("vv", "w"), ("w", "vv")):
        if a in nome:
            v.add(nome.replace(a, b, 1))
    if "-" not in nome and len(nome) > 5:
        v.add(nome[:len(nome) // 2] + "-" + nome[len(nome) // 2:])
    out = {x + "." + tld for x in v if x and x != nome and re.fullmatch(r"[a-z0-9-]+", x)}
    out |= {nome + "." + t for t in TLD_SIMILI if t != tld}
    out.discard(dominio)
    return sorted(out)[:90]


def _esiste(nome):
    try:
        return bool(dns(nome, "A") or dns(nome, "NS"))
    except Exception:                         # noqa: BLE001
        return False


def controlla(ente, avanza=None):
    """Un giro completo sul perimetro. Salva lo stato e ritorna il risultato."""
    domini = ente.get("domini", [])
    prima = model.perimetro(ente)
    esiti, noti, ip_pub, errori = [], {}, {}, []

    def add(k, livello, dove, extra="", misura="PR.IR-01"):
        esiti.append({"k": k, "livello": livello, "dove": dove, "extra": extra, "misura": misura})

    passi = max(1, len(domini) * 4 + 2)
    fatto = [0]

    def passo(t):
        fatto[0] += 1
        if avanza:
            avanza(min(0.99, fatto[0] / passi), t)

    for dom in domini:
        passo(dom)
        try:
            spf = [t for t in _txt(dom) if t.lower().startswith("v=spf1")]
            dmarc = [t for t in _txt("_dmarc." + dom) if t.lower().startswith("v=dmarc1")]
            mx = dns(dom, "MX")
        except Exception as e:                # noqa: BLE001
            errori.append("DNS %s: %s" % (dom, e))
            continue
        if not spf:
            add("spf_assente", "migliorare" if mx else "ok", dom, misura="PR.DS-02")
        elif re.search(r"[+]all\b", spf[0]):
            add("spf_aperto", "urgente", dom, spf[0][:120], "PR.DS-02")
        elif re.search(r"\?all\b", spf[0]) or not re.search(r"[-~]all\b|redirect=", spf[0]):
            add("spf_debole", "migliorare", dom, spf[0][:120], "PR.DS-02")
        else:
            add("spf_ok", "ok", dom, misura="PR.DS-02")
        pol = re.search(r"\bp=(\w+)", dmarc[0]).group(1).lower() if dmarc and re.search(r"\bp=\w+", dmarc[0]) else ""
        if not dmarc:
            add("dmarc_assente", "migliorare", dom, misura="PR.DS-02")
        elif pol == "none":
            add("dmarc_none", "migliorare", dom, misura="PR.DS-02")
        else:
            add("dmarc_ok", "ok", dom, pol, "PR.DS-02")
        passo(dom)
        sub = sottodomini(dom)
        if sub is None:
            errori.append("crt.sh %s" % dom)
            sub = (prima.get("sottodomini", {}) or {}).get(dom, [])
        noti[dom] = sub
        passo(dom)
        for nome in [dom, "www." + dom] + sub[:40]:
            try:
                for a in dns(nome, "A"):
                    if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", a) and ipaddress.ip_address(a).is_global:
                        ip_pub.setdefault(a, set()).add(nome)
            except Exception:                 # noqa: BLE001
                pass
        for nome in (dom, "www." + dom):
            sc = scadenza_certificato(nome, 443, nome)
            if sc:
                giorni = (sc - datetime.now(timezone.utc)).days
                if giorni < 0:
                    add("cert_scaduto", "urgente", nome, model.locale(sc, False), "PR.DS-02")
                elif giorni < 30:
                    add("cert_scade", "migliorare", nome, model.locale(sc, False), "PR.DS-02")
        passo(dom)
        with ThreadPoolExecutor(max_workers=10) as ex:
            cand = [c for c in simili(dom) if c not in domini]
            for nome, ok in zip(cand, ex.map(_esiste, cand)):
                if ok:
                    add("simile", "migliorare", nome, dom, "DE.CM-01")

    kev = None
    for ip, nomi in sorted(ip_pub.items())[:40]:
        passo(ip)
        try:
            d = _get("https://internetdb.shodan.io/" + ip, timeout=15)
        except urllib.error.HTTPError as e:
            if e.code == 404:                 # indirizzo senza nulla di esposto noto
                continue
            errori.append("InternetDB %s" % ip); continue
        except Exception:                     # noqa: BLE001
            errori.append("InternetDB %s" % ip); continue
        chi = "%s (%s)" % (ip, ", ".join(sorted(nomi)[:2]))
        for porta in d.get("ports", []):
            if porta in ESPOSTE:
                add("porta_" + ESPOSTE[porta], "urgente" if porta in URGENTI else "migliorare",
                    chi, str(porta))
        vulns = d.get("vulns") or []
        if vulns:
            if kev is None:
                kev = _kev_ids()
            sfruttate = sorted(set(vulns) & kev)
            if sfruttate:
                add("kev", "urgente", chi, ", ".join(sfruttate[:6]), "ID.RA-01")
            else:
                add("vulns", "migliorare", chi, str(len(vulns)), "ID.RA-01")

    # novita' rispetto al giro precedente
    primo = not prima.get("utc")
    chiavi_prima = {(e["k"], e["dove"]) for e in prima.get("esiti", [])}
    for e in esiti:
        e["nuovo"] = (not primo) and e["livello"] != "ok" and (e["k"], e["dove"]) not in chiavi_prima
    sub_prima = prima.get("sottodomini", {}) or {}
    if not primo:
        for dom, sub in noti.items():
            for n in sorted(set(sub) - set(sub_prima.get(dom, []))):
                esiti.append({"k": "sottodominio", "livello": "migliorare", "dove": n, "extra": dom,
                              "misura": "ID.AM-01", "nuovo": True})
    dati = {"utc": model.iso(), "domini": domini, "esiti": esiti, "sottodomini": noti,
            "ip": {k: sorted(v) for k, v in ip_pub.items()}, "errori": errori,
            "novita": sum(1 for e in esiti if e.get("nuovo")), "primo": primo}
    model.salva_perimetro(ente, dati)
    model.registra("presidio-perimetro", ente=ente.get("nome"), domini=domini,
                   novita=dati["novita"], errori=len(errori))
    return dati
