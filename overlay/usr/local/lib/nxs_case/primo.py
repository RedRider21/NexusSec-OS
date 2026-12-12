# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Primo intervento: raccolta da un computer ACCESO e sospetto - logica pura.

Il computer sospetto non si avvia con NexusSec (spegnerlo farebbe sparire
proprio cio' che serve: processi, connessioni, utenti collegati). Si prepara
invece una chiavetta con gli script di raccolta (share/nexussec/raccolta:
PowerShell per Windows, sh per Linux, SOLO letture), li si esegue sul
computer, e la cartella dei risultati si importa qui nel caso:

    <caso>/primo-intervento/<COMPUTER>-<data>/     copia integrale, mai toccata
    <caso>/primo-intervento/<COMPUTER>-<data>.esito.json   esame di NexusSec
    <caso>/indicatori.json                         indicatori caricati

All'importazione ogni file viene riconfrontato con il manifesto delle impronte
scritto dallo script sul posto, e tutto finisce nella catena di custodia.
L'esame segnala "elementi da guardare" con regole semplici e spiegate: non
e' un antivirus e non decide nulla, indica dove guardare per primo.
"""
from __future__ import annotations

import csv
import hashlib
import ipaddress
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from datetime import datetime, timezone

from nxs_case import model

RISORSE = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..",
                                        "share", "nexussec", "raccolta"))
SCRIPT = ("raccogli.cmd", "raccogli.ps1", "raccogli.sh", "LEGGIMI.txt")
CARTELLA = "nxs-raccolta"

csv.field_size_limit(1 << 24)

# --- regole degli "elementi da guardare" ------------------------------------
# cartelle da cui un programma legittimo di rado parte
DIR_SOSP = re.compile(
    r"([\\/](windows[\\/])?temp[\\/]|[\\/]tmp[\\/]|[\\/]downloads[\\/]|users[\\/]public[\\/]|"
    r"\$recycle\.bin|[\\/]perflogs[\\/]|appdata[\\/]roaming[\\/][^\\/]+\.(exe|dll|scr)$|"
    r"^/dev/shm/|^/var/tmp/|^/tmp/)", re.I)
CMD_SOSP = [
    (re.compile(r"powershell.*\s-(e|en|enc|encodedcommand)\s+[A-Za-z0-9+/=]{16,}", re.I), "PowerShell con comando codificato"),
    (re.compile(r"-(w|windowstyle)\s+h(idden)?\b", re.I), "finestra nascosta"),
    (re.compile(r"downloadstring|downloadfile|invoke-webrequest|\biwr\s|net\.webclient|start-bitstransfer", re.I), "scarica da Internet"),
    (re.compile(r"\biex\b|invoke-expression|frombase64string", re.I), "esegue codice costruito al volo"),
    (re.compile(r"mshta(\.exe)?\s+[\"']?(https?|vbscript|javascript):", re.I), "mshta con script remoto"),
    (re.compile(r"regsvr32.*(/i:\s*https?|scrobj)", re.I), "regsvr32 con script remoto"),
    (re.compile(r"rundll32.*(javascript:|https?://)", re.I), "rundll32 con script"),
    (re.compile(r"certutil.*-(urlcache|decode)", re.I), "certutil usato per scaricare o decodificare"),
    (re.compile(r"bitsadmin.*/transfer", re.I), "bitsadmin scarica un file"),
    (re.compile(r"(wscript|cscript)(\.exe)?\s.*\.(js|jse|vbs|vbe|wsf)\b", re.I), "script Windows"),
    (re.compile(r"(curl|wget)\s[^|;]*\|\s*(ba|da|z)?sh\b", re.I), "scarica ed esegue (curl | sh)"),
    (re.compile(r"/dev/tcp/|\bnc(at)?\s.*\s-e\s|\bsocat\s.*exec", re.I), "shell inversa"),
    (re.compile(r"base64\s+(-d|--decode)", re.I), "decodifica base64"),
    (re.compile(r"python[23]?\s+-c\s+.*socket", re.I), "python con socket"),
]
SISTEMA_WIN = {"svchost.exe", "lsass.exe", "csrss.exe", "winlogon.exe", "services.exe", "smss.exe",
               "explorer.exe", "spoolsv.exe", "taskhostw.exe", "conhost.exe", "dllhost.exe",
               "rundll32.exe", "wininit.exe", "lsm.exe"}
PORTE_SOSP = {4444, 1337, 31337, 6666, 6667, 6697, 12345, 54321}
EST_RISCHIO = re.compile(r"\.(exe|scr|com|pif|hta|js|jse|vbs|vbe|wsf|ps1|bat|cmd|msi|iso|img|lnk|jar|dll|apk|elf|sh)$", re.I)
EV_ACCESSI = {4624, 4625, 4648, 4672, 4720, 4722, 4724, 4728, 4732, 4738}

VOCI = ("processi", "connessioni", "utenti", "avvio", "eventi", "browser", "indicatori")


# --- utilita' -----------------------------------------------------------------
def sha256(p):
    return model.sha256(p)


def iso(epoch):
    try:
        return datetime.fromtimestamp(float(epoch), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OSError, OverflowError):
        return ""


def da_iso(s):
    """ISO con Z o con fuso (+0100, +01:00) -> datetime UTC, o None."""
    s = (s or "").strip()
    if not s:
        return None
    if re.match(r"^\d{9,11}$", s):
        try:
            return datetime.fromtimestamp(int(s), timezone.utc)
        except (ValueError, OSError):
            return None
    s = s.replace("Z", "+0000")
    s = re.sub(r"([+-]\d\d):(\d\d)$", r"\1\2", s)
    for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%d %H:%M:%S%z"):
        try:
            return datetime.strptime(s, f).astimezone(timezone.utc)
        except ValueError:
            pass
    return None


def utc(s):
    d = da_iso(s)
    return d.strftime("%Y-%m-%d %H:%M:%S") if d else ""


def leggi(cartella, base):
    """Righe di <base>.csv (Windows) o <base>.tsv (Linux) come dizionari."""
    for est, sep in ((".csv", ","), (".tsv", "\t")):
        p = os.path.join(cartella, base + est)
        if os.path.isfile(p):
            try:
                with open(p, encoding="utf-8-sig", errors="replace", newline="") as f:
                    if sep == "\t":
                        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
                    return list(csv.DictReader(f))
            except (OSError, csv.Error):
                return []
    return None


def file_di(cartella, base):
    for est in (".csv", ".tsv"):
        if os.path.isfile(os.path.join(cartella, base + est)):
            return base + est
    return None


def _globale(ip):
    try:
        return ipaddress.ip_address(ip.strip("[]").split("%")[0]).is_global
    except ValueError:
        return False


def _host_porta(s):
    """'1.2.3.4:443', '[::1]:22', '*:*' -> (host, porta)."""
    s = (s or "").strip()
    m = re.match(r"^\[?(.*?)\]?:(\d+|\*)$", s)
    if not m:
        return s, ""
    return m.group(1).split("%")[0], m.group(2)


def programma(cmd):
    """Il programma lanciato da una riga di comando (primo elemento)."""
    cmd = (cmd or "").strip()
    if cmd.startswith('"'):
        return cmd[1:].split('"', 1)[0]
    m = re.match(r"^(.+?\.(exe|com|bat|cmd|ps1|vbs|js|scr|dll))(\s|$)", cmd, re.I)
    return m.group(1) if m else cmd.split(" ", 1)[0]


def comando_sospetto(testo):
    t = testo or ""
    motivi = [m for r, m in CMD_SOSP if r.search(t)]
    if DIR_SOSP.search(programma(t)):
        motivi.append("parte da una cartella temporanea o pubblica")
    return motivi


# --- chiavetta di raccolta --------------------------------------------------
def prepara(dest):
    """Copia gli script in <dest>/nxs-raccolta. Ritorna la cartella."""
    if not os.path.isdir(dest):
        raise ValueError("cartella inesistente: %s" % dest)
    if not os.access(dest, os.W_OK):
        raise PermissionError(dest)
    d = os.path.join(dest, CARTELLA)
    os.makedirs(os.path.join(d, "risultati"), exist_ok=True)
    for f in SCRIPT:
        shutil.copyfile(os.path.join(RISORSE, f), os.path.join(d, f))
    try:
        os.chmod(os.path.join(d, "raccogli.sh"), 0o755)
    except OSError:
        pass
    return d


def _punti_di_montaggio():
    out = []
    try:
        with open("/proc/mounts", encoding="utf-8") as f:
            for r in f:
                mp = r.split()[1].replace("\\040", " ")
                if mp.startswith(("/media", "/mnt", "/run/media")) or mp.startswith(os.path.expanduser("~")):
                    out.append(mp)
    except OSError:
        pass
    return out


def raccolta_info(cartella):
    """Dati essenziali di una cartella di risultati, o None se non lo e'."""
    if not (file_di(cartella, "manifesto") and file_di(cartella, "raccolta")):
        return None
    r = (leggi(cartella, "raccolta") or [{}])[0]
    return {"cartella": cartella, "nome": os.path.basename(cartella.rstrip("/")),
            "computer": r.get("computer", "?"), "tipo": r.get("tipo", "?"),
            "inizio": r.get("inizio", ""), "fine": r.get("fine", "")}


def trova(extra=()):
    """Raccolte sui supporti montati (o nelle cartelle indicate)."""
    viste, out = set(), []
    for base in list(_punti_di_montaggio()) + list(extra):
        for cand in (os.path.join(base, CARTELLA, "risultati"), os.path.join(base, "risultati"), base):
            if not os.path.isdir(cand):
                continue
            nomi = [cand] + [os.path.join(cand, n) for n in sorted(os.listdir(cand))]
            for c in nomi:
                info = os.path.isdir(c) and raccolta_info(c)
                if info and os.path.realpath(c) not in viste:
                    viste.add(os.path.realpath(c))
                    out.append(info)
    return out


def importate(caso):
    d = os.path.join(caso.dir, "primo-intervento")
    out = []
    if os.path.isdir(d):
        for n in sorted(os.listdir(d)):
            c = os.path.join(d, n)
            if os.path.isdir(c):
                info = raccolta_info(c)
                if info:
                    info["esito"] = esito(caso, n)
                    out.append(info)
    return out


def esito(caso, nome):
    try:
        with open(os.path.join(caso.dir, "primo-intervento", nome + ".esito.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


# --- importazione -------------------------------------------------------------
def verifica_manifesto(cartella):
    """Confronta ogni file con il manifesto scritto sul posto."""
    righe = leggi(cartella, "manifesto") or []
    ok, diversi, mancanti = 0, [], []
    for r in righe:
        f = (r.get("file") or "").strip()
        if not f or ".." in f.split("/"):
            continue
        p = os.path.join(cartella, f)
        if not os.path.isfile(p):
            mancanti.append(f)
        elif sha256(p).lower() != (r.get("sha256") or "").strip().lower():
            diversi.append(f)
        else:
            ok += 1
    return {"ok": ok, "diversi": diversi, "mancanti": mancanti, "voci": len(righe)}


def importa(caso, sorgente, avanza=None):
    info = raccolta_info(sorgente)
    if not info:
        return (False, "la cartella non contiene una raccolta NexusSec (manca il manifesto)")
    base = os.path.join(caso.dir, "primo-intervento")
    os.makedirs(base, exist_ok=True)
    dest = os.path.join(base, info["nome"])
    if os.path.exists(dest):
        return (False, "raccolta gia' importata in questo caso: %s" % info["nome"])
    if avanza:
        avanza("Copia della raccolta nel caso...")
    shutil.copytree(sorgente, dest)
    if avanza:
        avanza("Controllo delle impronte con il manifesto...")
    ver = verifica_manifesto(dest)
    man = file_di(dest, "manifesto")
    caso.registra("PRIMO INTERVENTO IMPORTATO",
                  "raccolta=%s computer=%s sistema=%s eseguita=%s..%s origine=%s manifesto_sha256=%s "
                  "file_verificati=%d diversi=%d mancanti=%d"
                  % (info["nome"], info["computer"], info["tipo"], info["inizio"], info["fine"],
                     sorgente, sha256(os.path.join(dest, man)), ver["ok"], len(ver["diversi"]),
                     len(ver["mancanti"])))
    es = esamina(caso, info["nome"], avanza)
    msg = "%s: %d file verificati, %d elementi da guardare" % (info["nome"], ver["ok"], len(es["sospetti"]))
    if ver["diversi"] or ver["mancanti"]:
        msg += " - ATTENZIONE: %d file non corrispondono al manifesto" % (len(ver["diversi"]) + len(ver["mancanti"]))
    return (True, msg)


# --- indicatori -------------------------------------------------------------
def indicatori(caso):
    try:
        with open(os.path.join(caso.dir, "indicatori.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def aggiungi_indicatori(caso, nuovi, fonte):
    voci = indicatori(caso)
    viste = {(v["kind"], v["value"]) for v in voci}
    n = 0
    for i in nuovi:
        k = (i.get("kind"), str(i.get("value") or "").strip().lower() if i.get("kind") in ("domain", "hash", "email") else str(i.get("value") or "").strip())
        if k[0] in ("ip", "domain", "url", "hash") and k[1] and k not in viste:
            viste.add(k)
            voci.append({"kind": k[0], "value": k[1], "fonte": i.get("fonte") or fonte,
                         "contesto": (i.get("contesto") or "")[:200]})
            n += 1
    with open(os.path.join(caso.dir, "indicatori.json"), "w", encoding="utf-8") as f:
        json.dump(voci, f, indent=1, ensure_ascii=False)
    caso.registra("INDICATORI CARICATI", "fonte=%s nuovi=%d totale=%d" % (fonte, n, len(voci)))
    return n


def leggi_indicatori(nome, testo):
    """STIX, MISP o elenco semplice: usa il lettore di HORUS se c'e'."""
    try:
        from nxs_horus import cti
        return cti.importa_file(nome, testo)["indicatori"]
    except ImportError:
        out = []
        for campo in re.split(r"[\s,;]+", testo):
            campo = campo.strip().replace("[.]", ".")
            if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", campo):
                out.append({"kind": "ip", "value": campo})
            elif re.match(r"^[a-f0-9]{32,64}$", campo, re.I):
                out.append({"kind": "hash", "value": campo.lower()})
            elif re.match(r"^https?://", campo, re.I):
                out.append({"kind": "url", "value": campo})
            elif re.match(r"^([a-z0-9-]+\.)+[a-z]{2,}$", campo, re.I):
                out.append({"kind": "domain", "value": campo.lower()})
        return out


class _Confronto:
    def __init__(self, voci):
        self.ip = {v["value"] for v in voci if v["kind"] == "ip"}
        self.dom = {v["value"].lower() for v in voci if v["kind"] == "domain"}
        self.hash = {v["value"].lower() for v in voci if v["kind"] == "hash"}
        for v in voci:
            if v["kind"] == "url":
                h = _host_url(v["value"])
                if h:
                    self.dom.add(h)

    def dominio(self, h):
        h = (h or "").lower().rstrip(".")
        return bool(h) and any(h == d or h.endswith("." + d) for d in self.dom)


def _host_url(u):
    m = re.match(r"^[a-z][a-z0-9+.-]*://(?:[^@/]*@)?(\[[^\]]+\]|[^/:?#]+)", u or "", re.I)
    return m.group(1).strip("[]").lower() if m else ""


# --- storici dei browser ---------------------------------------------------
def _1601(us):
    try:
        return datetime.fromtimestamp(int(us) / 1e6 - 11644473600, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError, OverflowError):
        return ""


def _1970(us):
    try:
        return datetime.fromtimestamp(int(us) / 1e6, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError, OverflowError):
        return ""


def browser(percorso):
    """Visite e download da una copia di History (Chromium) o places.sqlite
    (Firefox). Lavora su una copia temporanea: il reperto non viene aperto
    in scrittura (SQLite scrive anche solo per applicare il -wal)."""
    out = []
    tmp = tempfile.mkdtemp(prefix="nxs-browser-")
    try:
        db = os.path.join(tmp, "db")
        shutil.copyfile(percorso, db)
        if os.path.isfile(percorso + "-wal"):
            shutil.copyfile(percorso + "-wal", db + "-wal")
        con = sqlite3.connect(db)
        try:
            tabelle = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "visits" in tabelle and "urls" in tabelle:
                for t, url, tit in con.execute(
                        "SELECT v.visit_time, u.url, u.title FROM visits v JOIN urls u ON u.id=v.url"):
                    out.append(("visita", _1601(t), url or "", tit or ""))
                if "downloads" in tabelle:
                    q = ("SELECT d.start_time, d.target_path, c.url FROM downloads d LEFT JOIN "
                         "downloads_url_chains c ON c.id=d.id AND c.chain_index=0"
                         if "downloads_url_chains" in tabelle else
                         "SELECT start_time, target_path, '' FROM downloads")
                    for t, dest, url in con.execute(q):
                        out.append(("download", _1601(t), url or "", dest or ""))
            elif "moz_historyvisits" in tabelle:
                for t, url, tit in con.execute(
                        "SELECT v.visit_date, p.url, p.title FROM moz_historyvisits v "
                        "JOIN moz_places p ON p.id=v.place_id"):
                    out.append(("visita", _1970(t), url or "", tit or ""))
                if "moz_annos" in tabelle:
                    for t, dest, url in con.execute(
                            "SELECT a.dateAdded, a.content, p.url FROM moz_annos a "
                            "JOIN moz_anno_attributes n ON n.id=a.anno_attribute_id "
                            "JOIN moz_places p ON p.id=a.place_id "
                            "WHERE n.name='downloads/destinationFileURI'"):
                        out.append(("download", _1970(t), url or "", (dest or "").replace("file://", "")))
        finally:
            con.close()
    except (OSError, sqlite3.Error):
        pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return [r for r in out if r[1]]


def _nome_browser(f):
    parti = f.split("_")
    return "%s (%s)" % (parti[1], parti[0]) if len(parti) > 2 else f


# --- esame ------------------------------------------------------------------
def esamina(caso, nome, avanza=None):
    """Esamina una raccolta importata e salva <nome>.esito.json."""
    c = os.path.join(caso.dir, "primo-intervento", nome)
    info = raccolta_info(c) or {}
    conf = _Confronto(indicatori(caso))
    sosp, voci = [], {}
    giorni = 14
    ora = time.time()

    def nota(cat, testo, dove="", quando=""):
        sosp.append({"cat": cat, "testo": testo, "dove": dove, "quando": quando})

    def voce(vid, base, n):
        f = file_di(c, base) if base else None
        voci[vid] = {"id": vid, "n": n, "file": f or "",
                     "sha256": sha256(os.path.join(c, f)) if f else "",
                     "stato": "fatto" if n is not None else "assente"}

    if avanza:
        avanza("Esame di processi ed eseguibili...")
    # -- processi ed eseguibili
    proc = leggi(c, "processi")
    ese = {(r.get("percorso") or "").lower(): r for r in (leggi(c, "eseguibili") or [])}
    pid_sosp = set()
    for r in proc or []:
        perc = r.get("percorso") or ""
        nome_p = (r.get("nome") or os.path.basename(perc)).lower()
        motivi = []
        if perc and DIR_SOSP.search(perc):
            motivi.append("parte da una cartella temporanea o pubblica")
        if nome_p in SISTEMA_WIN and perc and not re.match(r"^[a-z]:\\windows\\", perc, re.I):
            motivi.append("ha il nome di un processo di sistema ma sta fuori da C:\\Windows")
        e = ese.get(perc.lower())
        if e:
            if e.get("firma") == "HashMismatch":
                motivi.append("firma digitale non valida")
            elif e.get("firma") in ("NotSigned", "NotTrusted", "UnknownError") and (
                    DIR_SOSP.search(perc) or re.search(r"\\users\\", perc, re.I)):
                motivi.append("non firmato, nella cartella di un utente")
            if e.get("cancellato") == "True" and not re.match(r"^/(usr|opt|snap|lib|bin|sbin)/", perc):
                motivi.append("l'eseguibile e' stato cancellato dal disco mentre gira")
            if (e.get("sha256") or "").lower() in conf.hash:
                motivi.append("impronta presente negli indicatori")
        motivi += [m for m in comando_sospetto(r.get("comando")) if m not in motivi]
        if motivi:
            pid_sosp.add(r.get("pid"))
            nota("processi", "%s: %s" % (r.get("nome") or os.path.basename(perc) or r.get("pid"), "; ".join(motivi)),
                 perc or r.get("comando", "")[:200], utc(r.get("avvio")))
    voce("processi", "processi", len(proc) if proc is not None else None)

    # -- connessioni
    if avanza:
        avanza("Esame delle connessioni...")
    conn = leggi(c, "connessioni")
    esterni = set()
    for r in conn or []:
        if "remoto" in r and "porta_remota" in r:          # Windows
            rip, rport = r.get("remoto", ""), r.get("porta_remota", "")
            proc_n, pid = r.get("processo", ""), r.get("pid", "")
        else:                                              # Linux (ss)
            rip, rport = _host_porta(r.get("remoto"))
            m = re.search(r'\("([^"]+)",pid=(\d+)', r.get("processo") or "")
            proc_n, pid = (m.group(1), m.group(2)) if m else ("", "")
        if not rip or rip in ("*", "0.0.0.0", "::"):
            continue
        if _globale(rip):
            esterni.add(rip)
        motivi = []
        if rip in conf.ip:
            motivi.append("indirizzo presente negli indicatori")
        if rport.isdigit() and int(rport) in PORTE_SOSP and _globale(rip):
            motivi.append("porta tipica di strumenti di controllo remoto (%s)" % rport)
        if pid and pid in pid_sosp and _globale(rip):
            motivi.append("aperta da un processo da guardare")
        if motivi:
            nota("connessioni", "connessione verso %s:%s (%s): %s" % (rip, rport, proc_n or pid, "; ".join(motivi)),
                 "%s:%s" % (rip, rport), utc(r.get("inizio")))
    voce("connessioni", "connessioni", len(conn) if conn is not None else None)
    dns = leggi(c, "dns") or []
    domini = sorted({(r.get("nome") or "").lower() for r in dns if r.get("nome")})
    for d in domini:
        if conf.dominio(d):
            nota("connessioni", "il computer ha risolto %s, presente negli indicatori" % d, d)

    # -- eventi / registri
    if avanza:
        avanza("Esame dei registri...")
    ev = leggi(c, "eventi")
    n_ev = len(ev) if ev is not None else None
    falliti, creati = {}, []
    nomi_sid = {r.get("sid", ""): r.get("nome", "") for r in (leggi(c, "utenti") or []) if r.get("sid")}
    for r in ev or []:
        try:
            eid = int(r.get("id") or 0)
        except ValueError:
            continue
        d = dati_evento(r.get("dati"))
        q = utc(r.get("quando"))
        if eid in (1102, 104):
            nota("eventi", "registro degli eventi cancellato (%s)" % r.get("registro", ""), "", q)
        elif eid == 7045 and not re.search(r"\\(system32|syswow64)\\|program files|\\windows\\",
                                           d.get("ImagePath", ""), re.I):
            nota("eventi", "installato il servizio %s" % d.get("ServiceName", "?"), d.get("ImagePath", ""), q)
        elif eid in (1116, 1117):
            nota("eventi", "Defender: %s" % (d.get("ThreatName") or "minaccia rilevata"), d.get("Path", ""), q)
        elif eid == 4104 and comando_sospetto(d.get("ScriptBlockText")):
            nota("eventi", "script PowerShell: %s" % "; ".join(comando_sospetto(d.get("ScriptBlockText"))),
                 d.get("ScriptBlockText", "")[:200], q)
        elif eid == 4625:
            k = d.get("TargetUserName", "?")
            falliti[k] = falliti.get(k, 0) + 1
        elif eid == 4720:
            creati.append((d.get("TargetUserName", "?"), q, d.get("SubjectUserName", "")))
        elif eid == 4732 and d.get("TargetSid") == "S-1-5-32-544":
            chi = d.get("MemberName") or nomi_sid.get(d.get("MemberSid", ""), d.get("MemberSid", "?"))
            nota("utenti", "aggiunto agli amministratori: %s" % chi,
                 d.get("SubjectUserName", ""), q)
        elif eid == 4698 and not (d.get("TaskName", "").startswith("\\Microsoft\\")):
            nota("avvio", "creata l'attivita' pianificata %s" % d.get("TaskName", "?"), d.get("SubjectUserName", ""), q)
        elif eid == 1 and comando_sospetto(d.get("CommandLine")):
            nota("processi", "avviato %s: %s" % (os.path.basename(d.get("Image", "")), "; ".join(comando_sospetto(d.get("CommandLine")))),
                 d.get("CommandLine", "")[:200], q)
        elif eid == 3 and d.get("DestinationIp") in conf.ip:
            nota("connessioni", "connessione verso %s (indicatori)" % d.get("DestinationIp"), d.get("Image", ""), q)
        elif eid == 22 and conf.dominio(d.get("QueryName")):
            nota("connessioni", "richiesta DNS di %s (indicatori)" % d.get("QueryName"), d.get("Image", ""), q)
    # registri Linux (journal, auth.log)
    righe_log = 0
    for f in ("registri.txt", "auth.log.txt", "secure.txt"):
        p = os.path.join(c, f)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            for riga in fh:
                righe_log += 1
                m = re.search(r"Failed password for (invalid user )?(\S+) from (\S+)", riga)
                if m:
                    k = "%s da %s" % (m.group(2), m.group(3))
                    falliti[k] = falliti.get(k, 0) + 1
                m = re.search(r"Accepted \S+ for (\S+) from (\S+)", riga)
                if m and _globale(m.group(2)):
                    nota("utenti", "accesso SSH di %s da un indirizzo pubblico (%s)" % (m.group(1), m.group(2)),
                         f, riga[:25].strip())
                m = re.search(r"new user: name=([^,\s]+)", riga)
                if m:
                    creati.append((m.group(1), riga[:25].strip(), ""))
    if righe_log and n_ev is None:
        n_ev = righe_log
    elif righe_log:
        n_ev += righe_log
    for k, n in sorted(falliti.items(), key=lambda x: -x[1]):
        if n >= 20:
            nota("utenti", "%d accessi falliti per %s" % (n, k), "")
    for u, q, chi in creati:
        nota("utenti", "creato l'utente %s" % u, chi, q)
    voce("eventi", "eventi" if file_di(c, "eventi") else None, n_ev)
    if voci["eventi"]["n"] is not None and not voci["eventi"]["file"]:
        for f in ("registri.txt", "auth.log.txt"):
            if os.path.isfile(os.path.join(c, f)):
                voci["eventi"].update(file=f, sha256=sha256(os.path.join(c, f)))
                break

    # -- utenti
    ut = leggi(c, "utenti")
    for r in ut or []:
        if r.get("uid") == "0" and r.get("nome") != "root":
            nota("utenti", "utente %s con privilegi di root (uid 0)" % r.get("nome"), "/etc/passwd")
    voce("utenti", "utenti", len(ut) if ut is not None else None)

    # -- avvio automatico e attivita' pianificate
    if avanza:
        avanza("Esame di avvio automatico e attivita' pianificate...")
    n_avv = None
    for base, campo in (("attivita", "comando"), ("avvio", "comando"), ("servizi", "comando")):
        righe = leggi(c, base)
        if righe is None:
            continue
        n_avv = (n_avv or 0) + len(righe)
        for r in righe:
            cmd = r.get(campo) or ""
            nome_v = r.get("nome") or ""
            motivi = comando_sospetto(cmd)
            if r.get("dove") == "WMI":
                motivi.append("sottoscrizione WMI (tecnica di persistenza)")
            if nome_v == "/etc/ld.so.preload" and cmd.strip():
                motivi.append("libreria caricata in tutti i programmi (ld.so.preload)")
            if base == "attivita":
                cre = da_iso(r.get("creata"))
                if cre and ora - cre.timestamp() < giorni * 86400 and not (r.get("cartella") or "").startswith("\\Microsoft\\"):
                    motivi.append("creata negli ultimi %d giorni" % giorni)
            if r.get("dove") == "ssh":
                m = da_iso(r.get("data"))
                if m and ora - m.timestamp() < giorni * 86400:
                    motivi.append("chiavi SSH autorizzate modificate negli ultimi %d giorni" % giorni)
            if motivi:
                nota("avvio", "%s: %s" % (nome_v or cmd[:60], "; ".join(dict.fromkeys(motivi))), cmd[:200],
                     utc(r.get("creata") or r.get("data")))
    f_avv = file_di(c, "attivita") and "attivita" or "avvio"
    voce("avvio", f_avv, n_avv)

    # -- browser
    if avanza:
        avanza("Lettura degli storici dei browser...")
    bdir = os.path.join(c, "browser")
    n_b = None
    if os.path.isdir(bdir):
        n_b = 0
        for f in sorted(os.listdir(bdir)):
            if f.endswith("-wal"):
                continue
            for tipo, q, url, extra in browser(os.path.join(bdir, f)):
                n_b += 1
                h = _host_url(url)
                if conf.dominio(h):
                    nota("browser", "%s di %s (indicatori)" % ("download" if tipo == "download" else "visita", h),
                         url[:200], q)
                elif tipo == "download" and EST_RISCHIO.search(extra or ""):
                    nota("browser", "scaricato %s da %s" % (re.split(r"[\\/]", extra)[-1], h or "?"),
                         _nome_browser(f), q)
    voci["browser"] = {"id": "browser", "n": n_b, "file": "browser/" if n_b is not None else "",
                       "sha256": "", "stato": "fatto" if n_b is not None else "assente"}

    # -- indicatori
    n_ind = len(indicatori(caso))
    voci["indicatori"] = {"id": "indicatori", "n": n_ind, "file": "indicatori.json" if n_ind else "",
                          "sha256": sha256(os.path.join(caso.dir, "indicatori.json")) if n_ind else "",
                          "stato": "fatto" if n_ind else "assente"}
    for s in sosp:
        if "indicatori" in s["testo"]:
            s["indicatore"] = True
    conta = {}
    for s in sosp:
        conta[s["cat"]] = conta.get(s["cat"], 0) + 1
    for v in voci.values():
        v["sospetti"] = conta.get(v["id"], 0)
    voci["indicatori"]["sospetti"] = sum(1 for s in sosp if s.get("indicatore"))

    out = {"nome": nome, "computer": info.get("computer"), "tipo": info.get("tipo"),
           "inizio": info.get("inizio"), "fine": info.get("fine"), "esaminato": model.ora_utc(),
           "verifica": verifica_manifesto(c), "voci": [voci[k] for k in VOCI],
           "sospetti": sosp, "ip_esterni": sorted(esterni), "domini": domini[:2000]}
    with open(os.path.join(caso.dir, "primo-intervento", nome + ".esito.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    caso.registra("PRIMO INTERVENTO ESAMINATO", "raccolta=%s elementi_da_guardare=%d indicatori=%d"
                  % (nome, len(sosp), n_ind))
    return out


def dati_evento(s):
    d = {}
    for parte in (s or "").split(";"):
        if "=" in parte:
            k, v = parte.split("=", 1)
            d[k.strip()] = v.strip()
    return d


def esporta_stix(caso, nome):
    """Indirizzi pubblici, domini risolti e impronte degli eseguibili da
    guardare, in un bundle STIX che HORUS (Minacce -> CTI) sa importare."""
    es = esito(caso, nome) or {}
    voci = [{"kind": "ip", "value": ip, "contesto": "connessione dal computer %s" % es.get("computer")}
            for ip in es.get("ip_esterni", [])]
    voci += [{"kind": "domain", "value": d, "contesto": "risolto dal computer %s" % es.get("computer")}
             for d in es.get("domini", []) if re.match(r"^([a-z0-9-]+\.)+[a-z]{2,}$", d)]
    c = os.path.join(caso.dir, "primo-intervento", nome)
    perc_sosp = {s["dove"].lower() for s in es.get("sospetti", []) if s["cat"] == "processi"}
    for r in leggi(c, "eseguibili") or []:
        if (r.get("percorso") or "").lower() in perc_sosp and r.get("sha256"):
            voci.append({"kind": "hash", "value": r["sha256"], "contesto": r.get("percorso")})
    try:
        from nxs_horus import cti
        bundle = cti.esporta_stix("NexusSec caso %s - %s" % (caso.meta.get("nome", ""), nome), voci)
    except ImportError:
        bundle = {"type": "bundle", "objects": [], "nota": "HORUS non disponibile", "voci": voci}
    os.makedirs(os.path.join(caso.dir, "reperti"), exist_ok=True)
    dest = os.path.join(caso.dir, "reperti", "indicatori-%s.stix.json" % nome)
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=1, ensure_ascii=False)
    caso.registra("INDICATORI ESPORTATI", "file=%s voci=%d sha256=%s" % (os.path.basename(dest), len(voci), sha256(dest)))
    return dest, len(voci)


def apri_incidente(caso, nome):
    """Crea un incidente nel Presidio NIS2 dell'ente in uso."""
    from nxs_presidio import model as pm
    ente = pm.ente_corrente()
    if not ente:
        raise LookupError("nessun ente nel Presidio")
    es = esito(caso, nome) or {}
    sosp = es.get("sospetti", [])
    inc = pm.nuovo_incidente(ente, "Caso forense \"%s\": %d elementi da guardare sul computer %s"
                             % (caso.meta.get("nome", ""), len(sosp), es.get("computer", "?")),
                             pm.iso(), sistemi=es.get("computer") or "")
    inc["indicatori"] = "; ".join(s["testo"] for s in sosp[:15])[:1500]
    inc["note_caso"] = caso.dir
    pm.salva_incidente(ente, inc)
    caso.registra("INCIDENTE APERTO NEL PRESIDIO", "ente=%s incidente=%s" % (ente.get("sigla", ""), inc["id"]))
    return ente, inc
