# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Presidio NIS2 - inventario della rete locale e controlli di base.

Solo LETTURE: connessione TCP alle porte di un elenco fisso, prima riga di
benvenuto (SSH), intestazioni e titolo della pagina (HTTP), scadenza del
certificato (HTTPS). Nessun tentativo di accesso, nessuna password provata,
nulla scritto sui dispositivi. Python puro: nmap nella live non c'e' di serie.

Un host e' "vivo" se una porta risponde, anche con un rifiuto (RST): il rifiuto
arriva solo da una macchina accesa. In piu' si legge la tabella ARP (`ip neigh`)
che si riempie durante la scansione: da li' arrivano i MAC.
"""
from __future__ import annotations

import errno
import html
import ipaddress
import os
import re
import socket
import ssl
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

PORTE = {
    21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 80: "http", 135: "msrpc",
    139: "netbios", 443: "https", 445: "smb", 515: "lpd", 631: "ipp",
    1433: "mssql", 3306: "mysql", 3389: "rdp", 5432: "postgres", 5900: "vnc",
    6379: "redis", 8080: "http", 8443: "https", 9100: "stampa", 9200: "elastic",
    27017: "mongodb",
}
DB = (1433, 3306, 5432, 6379, 9200, 27017)
MAX_HOST = 1024          # oltre una /22 il giro diventa troppo lungo per una finestra

# Famiglie di apparati di confine che compaiono di continuo nel catalogo CISA
# KEV (vulnerabilita' sfruttate davvero): se il banner o il titolo le nomina,
# si chiede di verificare la versione. Nessuna versione viene "indovinata".
FAMIGLIE_KEV = [
    (r"forti(gate|os|web|mail|manager)|fortinet", "Fortinet"),
    (r"ivanti|pulse secure|pulse connect", "Ivanti"),
    (r"citrix|netscaler", "Citrix"),
    (r"sonicwall", "SonicWall"),
    (r"globalprotect|pan-os|palo alto", "Palo Alto Networks"),
    (r"outlook web|owa|microsoft exchange", "Microsoft Exchange"),
    (r"confluence", "Atlassian Confluence"),
    (r"moveit", "Progress MOVEit"),
    (r"vcenter|vmware esxi|vsphere", "VMware"),
    (r"zyxel", "Zyxel"),
    (r"qnap|qts", "QNAP"),
    (r"d-link|dlink", "D-Link"),
    (r"draytek|vigor", "DrayTek"),
    (r"cisco asa|adaptive security|anyconnect", "Cisco"),
]


def reti_locali():
    """Reti IPv4 delle interfacce (escluse loopback e container)."""
    out = []
    try:
        r = subprocess.run(["ip", "-4", "-o", "addr", "show"], capture_output=True,
                           text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return out
    for riga in r.splitlines():
        p = riga.split()
        if len(p) < 4 or p[1] == "lo" or p[1].startswith(("podman", "docker", "veth", "cni", "tun", "tor", "tailscale", "wg", "zt")):
            continue
        try:
            n = ipaddress.ip_interface(p[3]).network
        except ValueError:
            continue
        if n.prefixlen >= 31 or not n.is_private:      # VPN punto-punto, indirizzi pubblici
            continue
        if n.prefixlen < 22:                        # rete enorme: si propone la /24 dell'host
            n = ipaddress.ip_interface(p[3].split("/")[0] + "/24").network
        if str(n) not in out:
            out.append(str(n))
    return out


def host_da_reti(reti):
    """Elenco degli indirizzi da provare. Errore leggibile se troppo grande."""
    tutti = []
    for r in reti:
        try:
            n = ipaddress.ip_network(r.strip(), strict=False)
        except ValueError:
            raise ValueError("rete non valida: %s" % r)
        if n.version != 4:
            raise ValueError("solo reti IPv4: %s" % r)
        if not n.is_private:
            raise ValueError("rete pubblica: %s (il Perimetro controlla ciò che è esposto su Internet)" % r)
        tutti.extend(str(h) for h in (n.hosts() if n.num_addresses > 2 else [n.network_address]))
    if len(tutti) > MAX_HOST:
        raise ValueError("troppi indirizzi (%d): al massimo %d per giro, dividi la rete" % (len(tutti), MAX_HOST))
    return tutti


def _prova(ip, porta, t=0.7):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(t)
    try:
        r = s.connect_ex((ip, porta))
    except OSError:
        return "no"
    finally:
        s.close()
    if r == 0:
        return "aperta"
    if r in (errno.ECONNREFUSED,):
        return "vivo"
    return "no"


def _ssh(ip):
    try:
        with socket.create_connection((ip, 22), timeout=2) as s:
            return s.recv(200).decode("latin-1", "replace").strip()
    except OSError:
        return ""


def _http(ip, porta, tls=False):
    """(server, titolo) della pagina iniziale. Nessun cookie, nessun login."""
    try:
        s = socket.create_connection((ip, porta), timeout=3)
        if tls:
            c = ssl.create_default_context(); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
            s = c.wrap_socket(s, server_hostname=ip)
        s.sendall(("GET / HTTP/1.0\r\nHost: %s\r\nUser-Agent: NexusSec-Presidio\r\n\r\n" % ip).encode())
        dati = b""
        s.settimeout(3)
        while len(dati) < 65536:
            b = s.recv(8192)
            if not b:
                break
            dati += b
        s.close()
    except (OSError, ssl.SSLError):
        return "", ""
    t = dati.decode("latin-1", "replace")
    m = re.search(r"^server:\s*(.+)$", t, re.I | re.M)
    tt = re.search(r"<title[^>]*>(.*?)</title>", t, re.I | re.S)
    return ((m.group(1).strip()[:80] if m else ""),
            (re.sub(r"\s+", " ", html.unescape(tt.group(1))).strip()[:80] if tt else ""))


def scadenza_certificato(host, porta=443, nome=None):
    """Data di scadenza (datetime UTC) del certificato presentato, o None."""
    try:
        c = ssl.create_default_context(); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
        with socket.create_connection((host, porta), timeout=4) as s:
            with c.wrap_socket(s, server_hostname=nome or host) as t:
                der = t.getpeercert(binary_form=True)
    except (OSError, ssl.SSLError, ValueError):
        return None
    if not der:
        return None
    # Con CERT_NONE getpeercert() e' vuoto: si decodifica il DER passando da
    # un file temporaneo (unica via nella libreria standard).
    fd, p = tempfile.mkstemp(suffix=".pem")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(ssl.DER_cert_to_PEM_cert(der))
        info = ssl._ssl._test_decode_cert(p)          # noqa: SLF001
        return datetime.fromtimestamp(ssl.cert_time_to_seconds(info["notAfter"]), timezone.utc)
    except (OSError, ValueError, KeyError, AttributeError):
        return None
    finally:
        os.unlink(p)


def _arp():
    out = {}
    try:
        r = subprocess.run(["ip", "neigh"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return out
    for riga in r.splitlines():
        m = re.match(r"(\d+\.\d+\.\d+\.\d+) .*lladdr ([0-9a-f:]{17})", riga)
        if m and "FAILED" not in riga:
            out[m.group(1)] = m.group(2)
    return out


def _gateway():
    try:
        r = subprocess.run(["ip", "-4", "route", "show", "default"], capture_output=True,
                           text=True, timeout=5).stdout
        return set(re.findall(r"via (\d+\.\d+\.\d+\.\d+)", r))
    except (OSError, subprocess.SubprocessError):
        return set()


def _nome(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except OSError:
        return ""


def _tipo(d):
    p = set(d["porte"])
    if d.get("gateway"):
        return "rete"
    t = " ".join(w["titolo"] + " " + w["server"] for w in d.get("web", [])).lower()
    if p & {9100, 515} or re.search(r"printer|stampant|laserjet|epson|brother|kyocera|ricoh|xerox", t):
        return "stampante"
    if re.search(r"router|gateway|firewall|fritz|mikrotik|ubiquiti|unifi|switch|access point", t) or \
            any(re.search(r, t) for r, _f in FAMIGLIE_KEV[:5]):
        return "rete"
    if p & set(DB) or (445 in p and 3389 in p) or 25 in p:
        return "server"
    if p & {135, 139, 445, 3389}:
        return "pc"
    if 22 in p:
        return "server"
    return "altro"


def scansiona(reti, avanza=None, ferma=None):
    """Ritorna {"dispositivi": [...], "esiti": [...], "reti": reti}.
    avanza(frazione, testo) viene chiamata dal thread di lavoro."""
    hosts = host_da_reti(reti)
    lavori = [(h, p) for h in hosts for p in PORTE]
    vivi, aperte = set(), {}
    fatti = 0
    with ThreadPoolExecutor(max_workers=160) as ex:
        for (h, p), r in zip(lavori, ex.map(lambda hp: _prova(*hp), lavori)):
            fatti += 1
            if ferma and ferma():
                ex.shutdown(cancel_futures=True)
                raise InterruptedError
            if r != "no":
                vivi.add(h)
            if r == "aperta":
                aperte.setdefault(h, []).append(p)
            if avanza and fatti % 400 == 0:
                avanza(0.75 * fatti / len(lavori), "%d/%d" % (fatti, len(lavori)))
    arp = _arp()
    gw = _gateway()
    for ip in arp:
        if ip in hosts:
            vivi.add(ip)
    disp = []
    elenco = sorted(vivi, key=lambda x: tuple(int(n) for n in x.split(".")))

    def dettaglio(ip):
        d = {"ip": ip, "mac": arp.get(ip, ""), "nome": _nome(ip),
             "porte": sorted(aperte.get(ip, [])), "gateway": ip in gw}
        if 22 in d["porte"]:
            d["ssh"] = _ssh(ip)
        # ogni servizio web per conto suo: su porte diverse girano spesso
        # programmi diversi (pannello della stampante sull'8080, sito sull'80)
        d["web"] = []
        for porta, tls in ((443, True), (8443, True), (80, False), (8080, False)):
            if porta in d["porte"]:
                srv, tit = _http(ip, porta, tls)
                d["web"].append({"porta": porta, "server": srv, "titolo": tit})
        d["server"] = next((w["server"] for w in d["web"] if w["server"]), "")
        d["titolo"] = next((w["titolo"] for w in d["web"] if w["titolo"]), "")
        for porta in (443, 8443):
            if porta in d["porte"]:
                sc = scadenza_certificato(ip, porta)
                if sc:
                    d["cert_scade"] = sc.strftime("%Y-%m-%dT%H:%M:%SZ")
                    break
        d["tipo"] = _tipo(d)
        return d

    with ThreadPoolExecutor(max_workers=24) as ex:
        for i, d in enumerate(ex.map(dettaglio, elenco)):
            disp.append(d)
            if avanza:
                avanza(0.75 + 0.25 * (i + 1) / max(1, len(elenco)), d["ip"])
    return {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "reti": list(reti),
            "dispositivi": len(disp), "inventario": disp, "esiti": valuta(disp)}


def _ver(s, rx):
    m = re.search(rx, s or "")
    return tuple(int(x) for x in m.groups()) if m else None


def valuta(disp):
    """Dai dispositivi agli esiti, raggruppati per tipo di problema.
    Ogni esito: k (chiave del testo), livello, misura (sottocategoria del
    Framework nazionale / NIST CSF 2.0 richiamata dalle specifiche ACN), dove."""
    gruppi = {}

    def add(k, livello, misura, dove, extra=""):
        g = gruppi.setdefault(k, {"k": k, "livello": livello, "misura": misura, "dove": [], "extra": extra})
        if dove not in g["dove"]:
            g["dove"].append(dove)

    ora = datetime.now(timezone.utc)
    for d in disp:
        chi = "%s (%s)" % (d["ip"], d["nome"]) if d.get("nome") else d["ip"]
        p = set(d["porte"])
        if 23 in p:
            add("telnet", "urgente", "PR.DS-02", chi)
        if 21 in p:
            add("ftp", "migliorare", "PR.DS-02", chi)
        if 3389 in p and d["tipo"] != "server":
            add("rdp", "migliorare", "PR.IR-01", chi)
        if 5900 in p:
            add("vnc", "migliorare", "PR.IR-01", chi)
        if p & set(DB):
            add("db", "migliorare", "PR.IR-01", chi)
        if (80 in p or 8080 in p) and not (443 in p or 8443 in p) and d["tipo"] in ("stampante", "rete"):
            add("http_admin", "migliorare", "PR.DS-02", chi)
        if d.get("cert_scade"):
            sc = datetime.strptime(d["cert_scade"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if sc < ora:
                add("cert_scaduto", "urgente", "PR.DS-02", chi)
            elif (sc - ora).days < 30:
                add("cert_scade", "migliorare", "PR.DS-02", chi)
        v = _ver(d.get("ssh"), r"OpenSSH_(\d+)\.(\d+)")
        if v and v < (8, 0):
            add("ssh_vecchio", "migliorare", "PR.PS-02", chi)
        for w in d.get("web", []):
            srv = w["server"]
            if _ver(srv, r"Apache/2\.(2)\.(\d+)") or (_ver(srv, r"Microsoft-IIS/(\d+)\.(\d+)") or (99, 0)) < (8, 5):
                add("web_vecchio", "migliorare", "PR.PS-02", "%s:%d" % (d["ip"], w["porta"]))
        testo = (" ".join(w["server"] + " " + w["titolo"] for w in d.get("web", [])) + " " +
                 d.get("ssh", "")).lower()
        for rx, fam in FAMIGLIE_KEV:
            if re.search(rx, testo):
                add("kev", "urgente" if d["tipo"] == "rete" else "migliorare", "ID.RA-01",
                    "%s (%s)" % (chi, fam))
                break
    if disp:
        add("inventario", "ok", "ID.AM-01", "%d" % len(disp))
    return list(gruppi.values())
