# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Raccolta dei risultati degli strumenti -> reperti, host, credenziali.

Nessuna dipendenza esterna, nessuna GUI. Si legge SOLO: i file degli strumenti
non vengono mai toccati; di ognuno si calcola l'impronta SHA-256, che finisce
nella relazione accanto a ogni reperto (la prova si puo' riverificare).

Formati letti (riconosciuti dal CONTENUTO, non dal nome):
  nmap / masscan XML (<nmaprun>), con lo script vulners e gli script ftp-anon,
  smb-protocols, ssl-cert, http-title; naabu JSONL; nuclei JSONL/JSON; httpx
  JSONL; nikto XML/JSON; sslscan XML; wpscan JSON; hydra (testo, -o FILE).

Revisione: ~/NexusSec-loot/relazione/revisione.json  {id_reperto: {"stato":
"confermato"|"falso"|"da verificare", "nota": "..."}}; i falsi positivi non
entrano nella relazione ma restano elencati in appendice.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import ipaddress
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

LOOT = Path(os.environ.get("NXS_LOOT") or os.path.expanduser("~/NexusSec-loot"))
CARTELLA = LOOT / "relazione"
REVISIONE = CARTELLA / "revisione.json"
SALTA = {"registro", "relazione", "casi", "presidio", "horus", "pratiche"}   # non sono risultati di scansione
MAX_FILE = 64 * 1024 * 1024


def loot():
    """Risultati da leggere: quelli della pratica aperta (nxs_pratiche),
    altrimenti ~/NexusSec-loot (NXS_LOOT per i collaudi vince sempre)."""
    if not os.environ.get("NXS_LOOT"):
        try:
            from nxs_pratiche import corrente
            return corrente.loot()
        except Exception:                               # noqa: BLE001
            pass
    return LOOT


def cartella_rel():
    """Dove vanno relazioni e revisione (della pratica aperta, se c'e')."""
    if not os.environ.get("NXS_LOOT"):
        try:
            from nxs_pratiche import corrente
            return corrente.relazione_dir()
        except Exception:                               # noqa: BLE001
            pass
    return CARTELLA


def file_revisione():
    return cartella_rel() / "revisione.json"
ESTENSIONI = (".xml", ".json", ".jsonl", ".txt", ".log", ".out")

GRAVITA = ("critica", "alta", "media", "bassa", "info")
_ORDINE = {g: i for i, g in enumerate(GRAVITA)}


def gravita_da_cvss(punti):
    """CVSS v3.x -> gravita' (scala ufficiale FIRST)."""
    try:
        p = float(punti)
    except (TypeError, ValueError):
        return None
    if p >= 9.0:
        return "critica"
    if p >= 7.0:
        return "alta"
    if p >= 4.0:
        return "media"
    if p > 0:
        return "bassa"
    return "info"


_GR_TESTO = {"critical": "critica", "high": "alta", "medium": "media", "moderate": "media",
             "low": "bassa", "info": "info", "informational": "info", "unknown": "info",
             "warn": "media", "warning": "media", "critica": "critica", "alta": "alta",
             "media": "media", "bassa": "bassa"}


def _gr(testo, cvss=None):
    g = _GR_TESTO.get(str(testo or "").strip().lower())
    return g or gravita_da_cvss(cvss) or "info"


# Regole sulle porte aperte (nmap/masscan/naabu): id -> (porte, gravita').
# Titoli e rimedi sono testi tradotti (chiavi rl.r.<id>.t / rl.r.<id>.r).
REGOLE_PORTE = {
    "telnet": ({23}, "alta"),
    "ftp": ({21}, "media"),
    "rdp": ({3389}, "media"),
    "smb": ({445, 139}, "media"),
    "vnc": ({5900, 5901}, "alta"),
    "db": ({3306, 5432, 1433, 1521, 27017, 6379, 9200, 5984, 11211}, "alta"),
    "snmp": ({161}, "media"),
    "admin": ({8080, 8443, 10000, 2082, 2083, 2086, 2087, 9090}, "bassa"),
}


# --------------------------------------------------------------- utilita'
def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _id(*parti):
    return hashlib.sha1("|".join(str(p) for p in parti).encode()).hexdigest()[:12]


def maschera(pw):
    pw = pw or ""
    return (pw[0] + "•" * min(7, max(3, len(pw) - 1))) if pw else ""


class Raccolta:
    def __init__(self):
        self.reperti = {}          # id -> dict
        self.host = {}             # indirizzo -> {"nomi": set, "os": str, "porte": {"80/tcp": {...}}}
        self.credenziali = []
        self.fonti = {}            # percorso relativo -> {"sha256", "strumento", "mtime"}
        self.errori = []

    # ---- host e servizi
    def porta(self, ip, porta, proto="tcp", servizio="", prodotto="", versione="", fonte=""):
        h = self.host.setdefault(ip, {"nomi": set(), "os": "", "porte": {}})
        k = "%s/%s" % (porta, proto)
        p = h["porte"].setdefault(k, {"servizio": "", "prodotto": "", "versione": "", "fonti": set()})
        for campo, v in (("servizio", servizio), ("prodotto", prodotto), ("versione", versione)):
            if v and not p[campo]:
                p[campo] = v
        if fonte:
            p["fonti"].add(fonte)
        return p

    def nome(self, ip, nome):
        if nome:
            self.host.setdefault(ip, {"nomi": set(), "os": "", "porte": {}})["nomi"].add(nome)

    # ---- reperti
    def reperto(self, titolo, gravita, host="", porta="", strumento="", fonte="", descrizione="",
                evidenza="", rimedio="", riferimenti=(), cvss=None, vettore="", regola=""):
        rid = _id(regola or titolo, host, porta)
        r = self.reperti.get(rid)
        if r:                                   # stesso problema da due strumenti: si uniscono
            r["strumenti"].add(strumento)
            r["fonti"].add(fonte)
            if _ORDINE[gravita] < _ORDINE[r["gravita"]]:
                r["gravita"] = gravita
            r["riferimenti"].update(riferimenti)
            if cvss and (r["cvss"] is None or cvss > r["cvss"]):
                r["cvss"], r["vettore"] = cvss, vettore or r["vettore"]
            if evidenza and evidenza not in r["evidenza"]:
                r["evidenza"] = (r["evidenza"] + "\n" + evidenza).strip()[:4000]
            return r
        r = {"id": rid, "titolo": titolo.strip()[:300], "gravita": gravita, "host": host,
             "porta": str(porta or ""), "strumenti": {strumento}, "fonti": {fonte},
             "descrizione": (descrizione or "").strip()[:3000], "evidenza": (evidenza or "").strip()[:4000],
             "rimedio": (rimedio or "").strip()[:3000], "riferimenti": set(riferimenti),
             "cvss": cvss, "vettore": vettore or "", "regola": regola}
        self.reperti[rid] = r
        return r


# --------------------------------------------------------------- lettori
def _nmap(rac, radice, fonte):
    strumento = (radice.get("scanner") or "nmap").lower()
    for h in radice.iter("host"):
        st = h.find("status")
        if st is not None and st.get("state") not in (None, "up"):
            continue
        ip = ""
        for a in h.findall("address"):
            if a.get("addrtype") in ("ipv4", "ipv6"):
                ip = a.get("addr", "")
                break
        if not ip:
            continue
        rac.host.setdefault(ip, {"nomi": set(), "os": "", "porte": {}})
        for hn in h.iter("hostname"):
            rac.nome(ip, hn.get("name", ""))
        om = h.find("os/osmatch")
        if om is not None and not rac.host[ip]["os"]:
            rac.host[ip]["os"] = om.get("name", "")
        for p in h.iter("port"):
            stato = p.find("state")
            if stato is not None and stato.get("state") != "open":
                continue
            num, proto = p.get("portid", ""), p.get("protocol", "tcp")
            s = p.find("service")
            serv = s.get("name", "") if s is not None else ""
            prod = s.get("product", "") if s is not None else ""
            ver = s.get("version", "") if s is not None else ""
            rac.porta(ip, num, proto, serv, prod, ver, fonte)
            _regole_porta(rac, ip, int(num) if num.isdigit() else 0, proto, serv, strumento, fonte)
            for sc in p.findall("script"):
                _nmap_script(rac, ip, num, sc, strumento, fonte)
        for sc in h.findall("hostscript/script"):
            _nmap_script(rac, ip, "", sc, strumento, fonte)


def _regole_porta(rac, ip, num, proto, serv, strumento, fonte):
    for rid, (porte, gr) in REGOLE_PORTE.items():
        if num in porte or (rid == "snmp" and proto == "udp" and num == 161):
            if rid == "snmp" and proto != "udp":
                continue
            rac.reperto("", gr, ip, str(num) if proto == "tcp" else "%s/%s" % (num, proto), strumento, fonte,
                        evidenza="%s/%s %s" % (num, proto, serv), regola="porta-" + rid)


def _nmap_script(rac, ip, porta, sc, strumento, fonte):
    sid, out = sc.get("id", ""), sc.get("output", "") or ""
    if sid == "vulners":
        for riga in out.splitlines():
            m = re.match(r"\s*((?:CVE|PRION:CVE)-\d{4}-\d+|[A-Z]+[-:][\w.-]+)\s+(\d+(?:\.\d+)?)\s+(\S+)(\s+\*EXPLOIT\*)?", riga)
            if not m or not m.group(1).replace("PRION:", "").startswith("CVE-"):
                continue
            cve = m.group(1).replace("PRION:", "")
            punti = float(m.group(2))
            if punti < 4.0:
                continue
            rac.reperto(cve, gravita_da_cvss(punti), ip, porta, strumento, fonte,
                        evidenza=riga.strip(), riferimenti=[cve, m.group(3)], cvss=punti,
                        descrizione=("exploit pubblico disponibile" if m.group(4) else ""),
                        regola="cve-" + cve)
    elif sid == "ftp-anon" and "Anonymous FTP login allowed" in out:
        rac.reperto("", "alta", ip, porta, strumento, fonte, evidenza=out[:800], regola="ftp-anon")
    elif sid == "smb-protocols" and re.search(r"NT LM 0\.12|SMBv1", out):
        rac.reperto("", "alta", ip, porta, strumento, fonte, evidenza=out[:800], regola="smbv1")
    elif sid == "ssl-cert":
        m = re.search(r"Not valid after:\s*(\d{4}-\d{2}-\d{2})", out)
        if m and m.group(1) < _dt.date.today().isoformat():
            rac.reperto("", "media", ip, porta, strumento, fonte, evidenza=out[:600], regola="cert-scaduto")
    elif "VULNERABLE" in out and sid.startswith(("smb-vuln", "ssl-", "http-vuln", "rdp-vuln")):
        cves = set(re.findall(r"CVE-\d{4}-\d+", out))
        rac.reperto(sid, "alta", ip, porta, strumento, fonte, evidenza=out[:1500],
                    riferimenti=cves, regola="nse-" + sid)


def _righe_json(testo):
    testo = testo.strip()
    if not testo:
        return []
    if testo[0] == "[":
        try:
            v = json.loads(testo)
            return v if isinstance(v, list) else []
        except ValueError:
            return []
    if testo[0] == "{":
        try:
            return [json.loads(testo)]
        except ValueError:
            pass
    out = []
    for riga in testo.splitlines():
        riga = riga.strip()
        if riga.startswith("{"):
            try:
                out.append(json.loads(riga))
            except ValueError:
                continue
    return out


def _host_di(url_o_host):
    s = str(url_o_host or "")
    m = re.match(r"^\w+://\[?([^/\]:]+)\]?(?::(\d+))?", s)
    if m:
        return m.group(1), m.group(2) or ("443" if s.startswith("https") else "80")
    m = re.match(r"^([^:/]+)(?::(\d+))?$", s)
    return (m.group(1), m.group(2) or "") if m else (s, "")


def _nuclei(rac, voci, fonte):
    for v in voci:
        info = v.get("info") or {}
        cl = info.get("classification") or {}
        host, porta = _host_di(v.get("matched-at") or v.get("host") or "")
        ip = v.get("ip") or host
        if host and ip != host:
            rac.nome(ip, host)
        cvss = cl.get("cvss-score")
        cves = cl.get("cve-id") or []
        if isinstance(cves, str):
            cves = [cves]
        rif = list(cves) + [x for x in (info.get("reference") or []) if isinstance(x, str)][:5]
        rac.reperto(info.get("name") or v.get("template-id", "nuclei"),
                    _gr(info.get("severity"), cvss), ip, porta, "nuclei", fonte,
                    descrizione=info.get("description", ""),
                    evidenza=(v.get("matched-at", "") + "\n" + " ".join(map(str, v.get("extracted-results") or [])))[:2000],
                    rimedio=info.get("remediation", ""), riferimenti=rif,
                    cvss=float(cvss) if isinstance(cvss, (int, float)) else None,
                    vettore=cl.get("cvss-metrics", ""), regola="nuclei-" + v.get("template-id", ""))


def _naabu(rac, voci, fonte):
    for v in voci:
        ip = v.get("ip") or v.get("host")
        porta = v.get("port")
        if isinstance(porta, dict):
            porta = porta.get("Port")
        if not ip or not porta:
            continue
        if v.get("host") and v.get("host") != ip:
            rac.nome(ip, v["host"])
        rac.porta(ip, porta, "tcp", fonte=fonte)
        _regole_porta(rac, ip, int(porta), "tcp", "", "naabu", fonte)


def _httpx(rac, voci, fonte):
    for v in voci:
        host, porta = _host_di(v.get("url") or v.get("input") or "")
        ip = (v.get("a") or [host])[0] if isinstance(v.get("a"), list) else (v.get("host") or host)
        if host != ip:
            rac.nome(ip, host)
        p = rac.porta(ip, v.get("port") or porta or "80", "tcp", v.get("scheme", "http"),
                      v.get("webserver", ""), "", fonte)
        tech = v.get("tech") or v.get("technologies") or []
        if tech and not p["prodotto"]:
            p["prodotto"] = ", ".join(tech[:4])


def _wpscan(rac, d, fonte):
    host, porta = _host_di(d.get("target_url", ""))
    trovate = []
    for nome, blocco in [("WordPress", d.get("version") or {})] + \
            [(k, v) for k, v in (d.get("plugins") or {}).items()] + \
            [(k, v) for k, v in (d.get("themes") or {}).items()]:
        for vul in (blocco or {}).get("vulnerabilities") or []:
            rif = (vul.get("references") or {}).get("cve") or []
            trovate.append((nome, vul, ["CVE-" + c if not str(c).startswith("CVE") else c for c in rif]))
    for nome, vul, rif in trovate:
        rac.reperto("%s: %s" % (nome, vul.get("title", "")), "alta", host, porta, "wpscan", fonte,
                    riferimenti=rif, evidenza=vul.get("fixed_in") and "corretto nella versione %s" % vul["fixed_in"] or "",
                    regola="wp-" + (vul.get("title") or nome))


def _nikto(rac, radice=None, voci=None, fonte=""):
    if radice is not None:
        for sd in radice.iter("scandetails"):
            ip, porta = sd.get("targetip", ""), sd.get("targetport", "")
            if sd.get("targethostname") and sd.get("targethostname") != ip:
                rac.nome(ip, sd.get("targethostname"))
            for it in sd.iter("item"):
                desc = (it.findtext("description") or "").strip()
                rac.reperto(desc[:160] or "nikto", "media" if it.get("osvdbid") not in (None, "0") else "bassa",
                            ip, porta, "nikto", fonte, descrizione=desc,
                            evidenza=(it.findtext("uri") or ""), regola="nikto-" + it.get("id", desc[:60]))
    for v in voci or []:
        ip, porta = v.get("ip", ""), v.get("port", "")
        for it in v.get("vulnerabilities") or []:
            msg = it.get("msg", "")
            rac.reperto(msg[:160] or "nikto", "bassa", ip, porta, "nikto", fonte,
                        descrizione=msg, evidenza=it.get("url", ""), regola="nikto-" + str(it.get("id", msg[:60])))


def _sslscan(rac, radice, fonte):
    for t in radice.iter("ssltest"):
        host, porta = t.get("host", ""), t.get("port", "")
        deboli = [c.get("cipher") for c in t.iter("cipher")
                  if c.get("strength") in ("null", "anonymous", "weak", "medium")]
        protos = [p.get("type", "") + p.get("version", "") for p in t.iter("protocol")
                  if p.get("enabled") == "1" and (p.get("version") in ("2", "3", "1.0", "1.1"))]
        if protos:
            rac.reperto("", "media", host, porta, "sslscan", fonte, evidenza=", ".join(protos), regola="tls-vecchio")
        if deboli:
            rac.reperto("", "media", host, porta, "sslscan", fonte, evidenza=", ".join(deboli[:20]), regola="cifrari-deboli")
        for h in t.iter("heartbleed"):
            if h.get("vulnerable") == "1":
                rac.reperto("Heartbleed (CVE-2014-0160)", "critica", host, porta, "sslscan", fonte,
                            riferimenti=["CVE-2014-0160"], cvss=7.5, regola="cve-CVE-2014-0160")


_HYDRA = re.compile(r"^\[(\d+)\]\[([\w-]+)\]\s+host:\s*(\S+)\s+login:\s*(.*?)\s+password:\s*(.*)$")


def _hydra(rac, testo, fonte):
    trovate = 0
    for riga in testo.splitlines():
        m = _HYDRA.match(riga.strip())
        if not m:
            continue
        porta, serv, host, utente, pw = m.groups()
        rac.credenziali.append({"host": host, "porta": porta, "servizio": serv, "utente": utente,
                                "password": maschera(pw), "fonte": fonte})
        rac.porta(host, porta, "tcp", serv, fonte=fonte)
        rac.reperto("", "alta", host, porta, "hydra", fonte,
                    evidenza="%s: %s / %s" % (serv, utente, maschera(pw)), regola="cred-deboli")
        trovate += 1
    return trovate


# --------------------------------------------------------------- lettura di un file
def leggi_file(rac, percorso, rel):
    try:
        if os.path.getsize(percorso) > MAX_FILE:
            return None
        with open(percorso, "rb") as f:
            testa = f.read(4096)
    except OSError:
        return None
    t = testa.lstrip()
    strumento = None
    try:
        if t.startswith(b"<"):
            radice = ET.parse(percorso).getroot()
            if radice.tag == "nmaprun":
                strumento = (radice.get("scanner") or "nmap").lower()
                _nmap(rac, radice, rel)
            elif radice.tag in ("niktoscan", "niktoscans"):
                strumento = "nikto"
                _nikto(rac, radice=radice, fonte=rel)
            elif radice.tag == "document" and radice.find("ssltest") is not None:
                strumento = "sslscan"
                _sslscan(rac, radice, rel)
        elif t.startswith((b"{", b"[")):
            testo = open(percorso, encoding="utf-8", errors="replace").read()
            voci = _righe_json(testo)
            prima = voci[0] if voci and isinstance(voci[0], dict) else {}
            if "template-id" in prima or "templateID" in prima:
                strumento = "nuclei"
                _nuclei(rac, voci, rel)
            elif "target_url" in prima and ("plugins" in prima or "version" in prima):
                strumento = "wpscan"
                _wpscan(rac, prima, rel)
            elif "vulnerabilities" in prima and ("ip" in prima or "host" in prima) and "port" in prima:
                strumento = "nikto"
                _nikto(rac, voci=voci, fonte=rel)
            elif "port" in prima and ("ip" in prima or "host" in prima) and "url" not in prima:
                strumento = "naabu"
                _naabu(rac, voci, rel)
            elif "url" in prima and ("status_code" in prima or "status-code" in prima or "webserver" in prima):
                strumento = "httpx"
                _httpx(rac, voci, rel)
        elif b"[DATA]" in testa or b"Hydra" in testa or b"host:" in testa:
            testo = open(percorso, encoding="utf-8", errors="replace").read()
            if _hydra(rac, testo, rel):
                strumento = "hydra"
    except (ET.ParseError, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        rac.errori.append("%s: %s" % (rel, e))
        return None
    if strumento:
        st = os.stat(percorso)
        rac.fonti[rel] = {"sha256": sha256(percorso), "strumento": strumento,
                          "mtime": _dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")}
    return strumento


def raccogli(cartella=None, dal=None, al=None):
    """Legge tutti i risultati in <cartella> (default ~/NexusSec-loot), solo i
    file modificati fra dal e al (date) se indicati."""
    radice = Path(cartella or loot())
    rac = Raccolta()
    for base, dirs, files in os.walk(radice):
        rel_base = os.path.relpath(base, radice)
        if rel_base == ".":
            dirs[:] = [d for d in dirs if d not in SALTA and not d.startswith(".")]
        for n in sorted(files):
            if not n.lower().endswith(ESTENSIONI) and "." in n:
                continue
            p = os.path.join(base, n)
            if dal or al:
                giorno = _dt.date.fromtimestamp(os.path.getmtime(p))
                if (dal and giorno < dal) or (al and giorno > al):
                    continue
            leggi_file(rac, p, os.path.relpath(p, radice))
    return rac


# --------------------------------------------------------------- revisione e perimetro
def revisione():
    try:
        d = json.loads(file_revisione().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def salva_revisione(d):
    cartella_rel().mkdir(parents=True, exist_ok=True)
    tmp = file_revisione().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, file_revisione())


def fuori_perimetro(host):
    """True se c'e' un perimetro compilato e l'host ne e' fuori."""
    try:
        from nxs_profiles import perimetro as P
        d = P.carica()
        if not (d["reti"] or d["domini"]):
            return False
        return not P.verifica([host], dati=dict(d, limite="perimetro", dal="", al="", orario=""))["ok"]
    except Exception:                                   # noqa: BLE001
        return False


def ordina(reperti):
    def chiave(r):
        try:
            ip = ipaddress.ip_address(r["host"])
            hk = (0, ip.version, int(ip))
        except ValueError:
            hk = (1, 0, r["host"])
        return (_ORDINE[r["gravita"]], -(r["cvss"] or 0), hk, r["porta"])
    return sorted(reperti, key=chiave)


def conteggi(reperti):
    c = {g: 0 for g in GRAVITA}
    for r in reperti:
        c[r["gravita"]] += 1
    return c
