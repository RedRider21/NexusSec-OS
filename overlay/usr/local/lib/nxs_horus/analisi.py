# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""HORUS Minacce: analisi di un'email sospetta e di un file sospetto.

REGOLA: tutto in SOLA LETTURA. Il file non si apre con nessun programma e non
si esegue; i link non si visitano. Si leggono i byte come dati. I controlli
online sono facoltativi (scelta nella finestra) e mandano fuori SOLO nomi di
dominio, indirizzi IP e impronte, MAI il contenuto.

Le spiegazioni non sono frasi: sono codici + argomenti ({"k": codice, "a": [...]})
che la pagina trasforma in testo tradotto (web/analisi.js), cosi' le 5 lingue
funzionano anche con i valori dentro.

Pezzi:
  - lettore OLE/CFB minimo + decompressione MS-OVBA: legge il codice delle
    macro VBA di .doc/.xls (OLE) e .docm/.xlsm/... (vbaProject.bin nello zip);
  - analisi email (stdlib `email`): mittente mostrato/reale, SPF/DKIM/DMARC,
    percorso dei server, link (testo diverso dall'indirizzo, imitazioni,
    domini nuovi), allegati (analizzati come file);
  - analisi file: tipo reale dai primi byte, estensione ingannevole, macro,
    PDF attivi, eseguibili, script, PowerShell codificato, indicatori;
  - regole YARA signature-base se l'utente le ha preparate (`yara --firme`).
"""
from __future__ import annotations

import base64
import datetime as _dt
import email
import email.policy
import hashlib
import io
import ipaddress
import json
import os
import re
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

MAX = 40 * 1024 * 1024
_RE_URL = re.compile(r"""\bhttps?://[^\s"'<>()\[\]{}\\^`|]{3,400}""", re.I)
_RE_IP = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
_RE_FILE = re.compile(r"\b[\w\-]{1,60}\.(?:exe|dll|scr|bin|ps1|vbs|vbe|js|jse|hta|bat|cmd|msi|lnk|jar)\b", re.I)
_RE_HREF = re.compile(r"""<a\b[^>]*?href\s*=\s*["']?([^"'\s>]+)["']?[^>]*>(.*?)</a>""", re.I | re.S)
_RE_TAG = re.compile(r"<[^>]+>")
_RE_B64PS = re.compile(r"-(?:e|en|enc|enco|encod|encode|encoded|encodedcommand)\b[\s\"'&+]+([A-Za-z0-9+/=]{16,})", re.I)

ACCORCIATORI = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly", "rebrand.ly",
                "cutt.ly", "shorturl.at", "rb.gy", "tiny.cc", "t.ly", "s.id", "v.gd"}
EST_PERICOLOSE = {"exe", "scr", "com", "pif", "bat", "cmd", "js", "jse", "vbs", "vbe", "wsf", "wsh",
                  "hta", "ps1", "msi", "lnk", "jar", "iso", "img", "vhd", "vhdx", "cpl", "reg", "chm",
                  "xll", "one", "appx", "msix"}
EST_MACRO = {"docm", "xlsm", "pptm", "dotm", "xltm", "xlam", "ppsm", "potm"}
EST_OFFICE = {"doc", "xls", "ppt", "dot", "xlt", "docx", "xlsx", "pptx"} | EST_MACRO
URGENZA = ("urgente", "immediatamente", "entro 24", "sospes", "bloccat", "verifica il tuo", "conferma i tuoi",
           "password", "scadut", "ultimo avviso", "pagamento", "fattura", "bonifico", "urgent", "immediately",
           "suspended", "verify your", "account locked", "invoice", "payment")
# parole delle macro: (espressione, codice spiegazione, peso)
_VBA = [
    (r"\b(Auto_?Open|AutoExec|Document_Open|Workbook_Open|Document_Close|Auto_Close|Workbook_Activate)\b", "vba.auto", 25),
    (r"URLDownloadToFile|MSXML2\.(Server)?XMLHTTP|WinHttp\.WinHttpRequest|Microsoft\.XMLHTTP|InternetOpenUrl", "vba.download", 25),
    (r"\bShell\b|WScript\.Shell|Shell\.Application|\.Run\b|ShellExecute|CreateProcess", "vba.esegue", 20),
    (r"powershell", "vba.powershell", 20),
    (r"ADODB\.Stream|SaveToFile|\bOpen\b.+\bFor\s+(Binary|Output)|\bPut\b\s*#", "vba.scrive", 15),
    (r"Environ\(|%TEMP%|%APPDATA%|GetSpecialFolder", "vba.cartella", 10),
    (r"\bChr[BW]?\s*\(|StrReverse|Base64|FromBase64String", "vba.nasconde", 10),
    (r"VirtualAlloc|RtlMoveMemory|CreateThread|kernel32", "vba.memoria", 25),
    (r"GetObject\(\"winmgmts|Win32_Process", "vba.wmi", 15),
]


# ------------------------------------------------------------ utilita'
def _impronte(b: bytes) -> dict:
    return {"sha256": hashlib.sha256(b).hexdigest(), "sha1": hashlib.sha1(b).hexdigest(),
            "md5": hashlib.md5(b).hexdigest(), "byte": len(b)}


def _ip_pubblico(s):
    try:
        ip = ipaddress.ip_address(s)
        return not (ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_multicast or ip.is_link_local)
    except ValueError:
        return False


def _host(url):
    m = re.match(r"https?://(?:[^@/]*@)?([^/:?#]+)", url, re.I)
    return (m.group(1).lower().rstrip(".") if m else "")


def _radice(dom):
    """Dominio registrabile (approssimato: ultime 2 etichette, 3 per co.uk & simili)."""
    p = [x for x in (dom or "").lower().strip(".").split(".") if x]
    if len(p) >= 3 and (p[-2] in ("co", "com", "gov", "ac", "org", "net", "edu") and len(p[-1]) == 2):
        return ".".join(p[-3:])
    return ".".join(p[-2:])


def _etichetta(dom):
    r = _radice(dom)
    return r.split(".")[0] if r else ""


def _distanza(a, b):
    if abs(len(a) - len(b)) > 3:
        return 9
    prec = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prec[j] + 1, cur[j - 1] + 1, prec[j - 1] + (ca != cb)))
        prec = cur
    return prec[-1]


def imita(dom, rif):
    """Vero se `dom` sembra imitare il dominio `rif` senza esserlo."""
    if not dom or not rif or _radice(dom) == _radice(rif):
        return False
    a, b = _etichetta(dom), _etichetta(rif)
    if len(b) < 4:
        return False
    if b in dom.replace(_radice(rif), ""):
        return True                               # fornitore-esempio-pagamenti.top
    return 0 < _distanza(a, b) <= (1 if len(b) < 7 else 2)


def _indicatori(testo: str) -> dict:
    urls = sorted(set(u.rstrip(".,;'\")") for u in _RE_URL.findall(testo)))[:200]
    ips = sorted({i for i in _RE_IP.findall(testo) if _ip_pubblico(i)})[:100]
    dom = sorted({_host(u) for u in urls if _host(u) and not _RE_IP.fullmatch(_host(u))})[:100]
    tutti = {f for f in _RE_FILE.findall(testo)}
    # niente pezzi di un nome gia' trovato (upd.exe -> pd.exe, d.exe)
    files = sorted((f for f in tutti if not any(g != f and g.lower().endswith(f.lower()) for g in tutti)),
                   key=str.lower)[:50]
    return {"url": urls, "ip": ips, "domain": dom, "file": files}


def _unisci(*ds):
    out = {"url": set(), "ip": set(), "domain": set(), "file": set(), "hash": set(), "email": set()}
    for d in ds:
        for k, v in (d or {}).items():
            out.setdefault(k, set()).update(v)
    return {k: sorted(v) for k, v in out.items() if v}


def _testo_bytes(b: bytes) -> str:
    """Testo leggibile da byte qualsiasi: latin-1 + UTF-16LE (stringhe Windows)."""
    t = b.decode("latin-1", "replace")
    try:
        u = b.decode("utf-16-le", "ignore")
        u = "".join(re.findall(r"[\x20-\x7e]{6,}", u))
    except Exception:                                    # noqa: BLE001
        u = ""
    return t + "\n" + u


# ------------------------------------------------------------ OLE / VBA
class OLE:
    """Lettore minimo del formato Compound File Binary (solo lettura)."""

    def __init__(self, b: bytes):
        if b[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise ValueError("non OLE")
        self.b = b
        self.ss = 1 << struct.unpack_from("<H", b, 0x1E)[0]
        self.mss = 1 << struct.unpack_from("<H", b, 0x20)[0]
        nfat, self.dir0 = struct.unpack_from("<II", b, 0x2C)
        self.cutoff, mf0, nmf, dif0, ndif = struct.unpack_from("<IIIII", b, 0x38)
        difat = list(struct.unpack_from("<109I", b, 0x4C))
        s, giri = dif0, 0
        while s < 0xFFFFFFFA and giri < 1000:
            v = struct.unpack_from("<%dI" % (self.ss // 4), self._sett(s))
            difat += v[:-1]
            s = v[-1]
            giri += 1
        self.fat = []
        for s in difat[:nfat]:
            if s >= 0xFFFFFFFA:
                continue
            self.fat += struct.unpack_from("<%dI" % (self.ss // 4), self._sett(s))
        self.minifat = []
        if nmf:
            mf = self._catena(mf0)
            self.minifat = list(struct.unpack_from("<%dI" % (len(mf) // 4), mf))
        dati = self._catena(self.dir0)
        self.voci = []
        for i in range(len(dati) // 128):
            e = dati[i * 128:(i + 1) * 128]
            ln = struct.unpack_from("<H", e, 64)[0]
            nome = e[:max(0, ln - 2)].decode("utf-16-le", "ignore")
            tipo = e[66]
            sx, dx, figlio = struct.unpack_from("<iii", e, 68)
            start, size = struct.unpack_from("<II", e, 116)
            self.voci.append({"nome": nome, "tipo": tipo, "sx": sx, "dx": dx, "figlio": figlio,
                              "start": start, "size": size})
        radice = self.voci[0] if self.voci else None
        self.mini = self._catena(radice["start"])[:radice["size"]] if radice and radice["size"] else b""
        self.percorsi = {}
        if self.voci:
            self._visita(self.voci[0]["figlio"], "")

    def _sett(self, n):
        o = (n + 1) * self.ss
        return self.b[o:o + self.ss]

    def _catena(self, s):
        out, visti = bytearray(), set()
        while s < 0xFFFFFFFA and s not in visti and s < len(self.fat) + 1:
            visti.add(s)
            out += self._sett(s)
            if s >= len(self.fat):
                break
            s = self.fat[s]
        return bytes(out)

    def _visita(self, i, base, prof=0):
        if i < 0 or i >= len(self.voci) or prof > 64:
            return
        v = self.voci[i]
        self._visita(v["sx"], base, prof + 1)
        self._visita(v["dx"], base, prof + 1)
        p = (base + "/" + v["nome"]).lstrip("/")
        self.percorsi[p.lower()] = i
        if v["tipo"] == 1:
            self._visita(v["figlio"], p, prof + 1)

    def flusso(self, percorso):
        i = self.percorsi.get(percorso.lower())
        if i is None:
            return None
        v = self.voci[i]
        if v["size"] < self.cutoff:
            out, s, visti = bytearray(), v["start"], set()
            while s < 0xFFFFFFFA and s < len(self.minifat) and s not in visti:
                visti.add(s)
                out += self.mini[s * self.mss:(s + 1) * self.mss]
                s = self.minifat[s]
            return bytes(out[:v["size"]])
        return self._catena(v["start"])[:v["size"]]


def ovba(data: bytes):
    """Decompressione MS-OVBA (codice delle macro)."""
    if not data or data[0] != 1:
        return None
    out, pos = bytearray(), 1
    while pos + 2 <= len(data):
        hdr = struct.unpack_from("<H", data, pos)[0]
        size = (hdr & 0x0FFF) + 3
        chunk = data[pos + 2:pos + size]
        pos += size
        if not hdr >> 15:
            out += chunk[:4096]
            continue
        inizio, i = len(out), 0
        while i < len(chunk):
            fb = chunk[i]
            i += 1
            for bit in range(8):
                if i >= len(chunk):
                    break
                if not (fb >> bit) & 1:
                    out.append(chunk[i])
                    i += 1
                else:
                    if i + 2 > len(chunk):
                        i = len(chunk)
                        break
                    tok = struct.unpack_from("<H", chunk, i)[0]
                    i += 2
                    bc = max((len(out) - inizio - 1).bit_length(), 4)
                    off = (tok >> (16 - bc)) + 1
                    ln = (tok & (0xFFFF >> bc)) + 3
                    if off > len(out):
                        return bytes(out)
                    for _ in range(ln):
                        out.append(out[-off])
    return bytes(out)


def macro_vba(b: bytes) -> list[dict]:
    """[{modulo, codice}] dalle macro di un file OLE (o vbaProject.bin)."""
    try:
        o = OLE(b)
    except Exception:                                    # noqa: BLE001
        return []
    out = []
    for p in list(o.percorsi):
        if not p.endswith("/dir") and p != "dir":
            continue
        base = p[:-3]
        d = ovba(o.flusso(p) or b"")
        if not d:
            continue
        i, nome, moduli = 0, None, []
        while i + 6 <= len(d):
            rid, sz = struct.unpack_from("<HI", d, i)
            if rid == 0x0009:
                sz = 6
            dati = d[i + 6:i + 6 + sz]
            i += 6 + sz
            if rid == 0x001A:
                nome = dati.decode("latin-1", "replace")
            elif rid == 0x0031 and nome:
                moduli.append((nome, struct.unpack_from("<I", dati)[0] if len(dati) >= 4 else 0))
                nome = None
        for nome, off in moduli:
            f = o.flusso(base + nome)
            if f is None:
                continue
            codice = ovba(f[off:]) or b""
            out.append({"modulo": nome, "codice": codice.decode("latin-1", "replace")[:200000]})
    if not out:                                         # ripiego: cerca "Attribut" compresso
        for p in o.percorsi:
            f = o.flusso(p) or b""
            k = f.find(b"\x00Attribut")
            if k > 3:
                c = ovba(f[k - 3:])
                if c and b"Attribute" in c:
                    out.append({"modulo": p.split("/")[-1], "codice": c.decode("latin-1", "replace")[:200000]})
    return out


def _analizza_vba(moduli):
    trovati, peso = [], 0
    testo = "\n".join(m["codice"] for m in moduli)
    for rx, cod, w in _VBA:
        m = re.search(rx, testo, re.I)
        if m:
            trovati.append({"k": cod, "a": [m.group(0)[:60]]})
            peso += w
    righe = [r.strip() for r in testo.splitlines()
             if re.search(r"https?://|powershell|Shell|URLDownload|\.exe", r, re.I)][:12]
    return trovati, peso, righe, testo


# ------------------------------------------------------------ tipo reale
def tipo_reale(b: bytes, nome: str = ""):
    """(codice_tipo, descrizione_breve). Dai primi byte, non dall'estensione."""
    h = b[:16]
    if h[:2] == b"MZ":
        return "pe", "eseguibile Windows"
    if h[:4] == b"\x7fELF":
        return "elf", "eseguibile Linux"
    if h[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
        return "macho", "eseguibile macOS"
    if h[:5] == b"%PDF-" or b"%PDF-" in b[:1024]:
        return "pdf", "documento PDF"
    if h[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return "ole", "documento Office vecchio formato (OLE)"
    if h[:4] == b"PK\x03\x04":
        try:
            z = zipfile.ZipFile(io.BytesIO(b))
            n = [x.lower() for x in z.namelist()]
            if "[content_types].xml" in n:
                if any(x.startswith("word/") for x in n):
                    return "ooxml", "documento Word"
                if any(x.startswith("xl/") for x in n):
                    return "ooxml", "foglio Excel"
                if any(x.startswith("ppt/") for x in n):
                    return "ooxml", "presentazione PowerPoint"
                return "ooxml", "documento Office"
            if "meta-inf/manifest.mf" in n:
                return "jar", "archivio Java"
        except zipfile.BadZipFile:
            pass
        return "zip", "archivio ZIP"
    if h[:4] == b"Rar!":
        return "rar", "archivio RAR"
    if h[:6] == b"7z\xbc\xaf\x27\x1c":
        return "7z", "archivio 7-Zip"
    if len(b) > 0x8006 and b[0x8001:0x8006] == b"CD001":
        return "iso", "immagine disco ISO"
    if h[:4] == b"\x4c\x00\x00\x00" and h[4:8] == b"\x01\x14\x02\x00":
        return "lnk", "collegamento Windows (LNK)"
    if h[:5] == b"{\\rtf":
        return "rtf", "documento RTF"
    if h[:3] == b"\x1f\x8b\x08":
        return "gz", "archivio gzip"
    testa = b[:2048].lower()
    if b"<html" in testa or b"<!doctype html" in testa or b"<script" in testa:
        return "html", "pagina HTML"
    if h[:2] in (b"\x89P", b"\xff\xd8", b"GI"):
        return "img", "immagine"
    if all(32 <= c < 127 or c in (9, 10, 13) for c in b[:4096]):
        return "testo", "testo"
    return "dati", "dati non riconosciuti"


_EST_PER_TIPO = {"pe": {"exe", "dll", "scr", "sys", "com", "cpl", "ocx", "msi"}, "pdf": {"pdf"},
                 "ole": {"doc", "xls", "ppt", "dot", "xlt", "msg", "msi"}, "rtf": {"rtf", "doc"},
                 "ooxml": EST_OFFICE - {"doc", "xls", "ppt", "dot", "xlt"} | {"xlam"},
                 "zip": {"zip"}, "rar": {"rar"}, "7z": {"7z"}, "iso": {"iso", "img"}, "lnk": {"lnk"},
                 "html": {"html", "htm", "shtml", "svg"}, "img": {"png", "jpg", "jpeg", "gif"},
                 "jar": {"jar"}, "gz": {"gz", "tgz"}}


# ------------------------------------------------------------ analisi file
def analizza_file(b: bytes, nome: str = "", profondo=True) -> dict:
    nome = os.path.basename(nome or "file")
    est = nome.rsplit(".", 1)[-1].lower() if "." in nome else ""
    tipo, desc = tipo_reale(b, nome)
    r = {"nome": nome, "impronte": _impronte(b), "tipo": tipo, "tipo_desc": desc, "estensione": est,
         "segni": [], "regole": [], "macro": [], "righe": [], "decodificato": [], "punteggio": 0}
    segni, peso = r["segni"], 0

    def segno(k, w, *a, regola=None):
        nonlocal peso
        segni.append({"k": k, "a": [str(x) for x in a], "w": w})
        peso += w
        if regola and regola not in r["regole"]:
            r["regole"].append(regola)

    # estensione
    parti = nome.lower().split(".")
    if len(parti) >= 3 and parti[-1] in EST_PERICOLOSE and parti[-2] in (
            "pdf", "doc", "docx", "xls", "xlsx", "jpg", "png", "txt", "zip"):
        segno("f.doppia", 30, nome, regola="Double_Extension")
    ok_est = _EST_PER_TIPO.get(tipo)
    if ok_est and est and est not in ok_est and tipo not in ("testo", "dati"):
        segno("f.est_diversa", 25, est, desc, regola="Extension_Mismatch")
    if est in EST_PERICOLOSE or tipo in ("pe", "lnk", "iso", "jar"):
        segno("f.eseguibile", 25, desc)

    testo = _testo_bytes(b[:8 * 1024 * 1024])
    # macro Office
    moduli = []
    if tipo == "ole":
        moduli = macro_vba(b)
    elif tipo == "ooxml":
        try:
            z = zipfile.ZipFile(io.BytesIO(b))
            for n in z.namelist():
                low = n.lower()
                if low.endswith("vbaproject.bin"):
                    moduli += macro_vba(z.read(n))
                if low.endswith(".rels"):
                    x = z.read(n).decode("utf-8", "replace")
                    for m in re.finditer(r'Target="([^"]+)"[^>]*TargetMode="External"', x):
                        if "attachedTemplate" in x or "oleObject" in x or "frame" in x.lower():
                            segno("f.modello_remoto", 30, m.group(1)[:120], regola="Office_Remote_Template")
                        testo += "\n" + m.group(1)
                if low.endswith(".xml") and ("sheet" in low or "document" in low) and z.getinfo(n).file_size < 4e6:
                    testo += "\n" + z.read(n).decode("utf-8", "replace")
                if low.startswith(("xl/macrosheets/", "xl/xlm")):
                    segno("f.xlm", 30, regola="Excel4_Macro")
        except (zipfile.BadZipFile, KeyError, RuntimeError):
            pass
    if moduli:
        trov, w, righe, codice = _analizza_vba(moduli)
        r["macro"] = [{"modulo": m["modulo"], "righe": len(m["codice"].splitlines())} for m in moduli]
        r["macro_cose"] = trov
        r["righe"] = righe
        testo += "\n" + codice
        segno("f.macro", 20, len(moduli))
        peso += w
        if any(t["k"] == "vba.auto" for t in trov) and any(t["k"] in ("vba.download", "vba.powershell") for t in trov):
            r["regole"].append("Office_AutoOpen_Downloader")
    elif est in EST_MACRO:
        segno("f.macro_est", 10, est)

    # PDF
    if tipo == "pdf":
        for chiave, cod, w in ((b"/JavaScript", "pdf.js", 25), (b"/JS", "pdf.js", 0), (b"/OpenAction", "pdf.apre", 10),
                               (b"/AA", "pdf.apre", 0), (b"/Launch", "pdf.lancia", 35),
                               (b"/EmbeddedFile", "pdf.allegato", 20), (b"/SubmitForm", "pdf.modulo", 10)):
            if chiave in b and w:
                segno(cod, w, chiave.decode(), regola={"pdf.js": "PDF_JavaScript", "pdf.apre": "PDF_AutoAction",
                                                       "pdf.lancia": "PDF_Launch", "pdf.allegato": "PDF_EmbeddedFile",
                                                       "pdf.modulo": "PDF_SubmitForm"}[cod])
        n_uri = b.count(b"/URI")
        if n_uri:
            segno("pdf.link", 0, n_uri)
    # RTF con oggetti
    if tipo == "rtf" and (b"\\objdata" in b or b"\\objupdate" in b):
        segno("rtf.oggetto", 30, regola="RTF_Embedded_Object")
    # eseguibile Windows
    if tipo == "pe":
        try:
            pe = struct.unpack_from("<I", b, 0x3C)[0]
            if b[pe:pe + 4] == b"PE\x00\x00":
                ts = struct.unpack_from("<I", b, pe + 8)[0]
                r["compilato"] = _dt.datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d")
                opt = pe + 24
                magic = struct.unpack_from("<H", b, opt)[0]
                ddir = opt + (96 if magic == 0x10B else 112)
                cert = struct.unpack_from("<II", b, ddir + 8 * 4)
                r["firmato"] = cert[1] > 0
                if not r["firmato"]:
                    segno("pe.non_firmato", 5)
        except struct.error:
            pass
        for api in ("VirtualAllocEx", "WriteProcessMemory", "CreateRemoteThread", "URLDownloadToFile",
                    "IsDebuggerPresent", "SetWindowsHookEx", "GetAsyncKeyState", "CryptEncrypt"):
            if api.encode() in b:
                segno("pe.api", 8, api)
        if b"UPX0" in b[:4096] or b"UPX!" in b[:4096]:
            segno("pe.compresso", 10, "UPX", regola="Packed_UPX")
    # LNK
    if tipo == "lnk" and re.search(r"powershell|cmd\.exe|mshta|wscript|rundll32", testo, re.I):
        segno("lnk.comando", 35, regola="LNK_Command")
    # script e testo: PowerShell codificato
    if re.search(r"powershell", testo, re.I):
        if tipo in ("testo", "html", "lnk") or est in ("ps1", "bat", "cmd", "vbs", "js", "hta"):
            segno("s.powershell", 15)
    for m in _RE_B64PS.finditer(testo):
        try:
            dec = base64.b64decode(m.group(1) + "===").decode("utf-16-le", "ignore")
        except (ValueError, UnicodeDecodeError):
            continue
        if dec.strip():
            r["decodificato"].append(dec[:600])
            testo += "\n" + dec
            if "PowerShell_EncodedCommand" not in r["regole"]:
                r["regole"].append("PowerShell_EncodedCommand")
                peso += 20
    if tipo == "html" and re.search(r"<form[^>]+action|type=[\"']?password", testo, re.I):
        segno("h.modulo_password", 30, regola="HTML_Credential_Form")
    # archivi: elenco dei file dentro
    if tipo == "zip" and profondo:
        try:
            z = zipfile.ZipFile(io.BytesIO(b))
            dentro = z.namelist()[:200]
            r["contenuto"] = dentro
            for n in dentro:
                e2 = n.rsplit(".", 1)[-1].lower() if "." in n else ""
                if e2 in EST_PERICOLOSE:
                    segno("z.eseguibile", 30, n, regola="Archive_With_Executable")
                    break
            if any(i.flag_bits & 1 for i in z.infolist()):
                segno("z.cifrato", 15)
        except (zipfile.BadZipFile, RuntimeError):
            pass

    ind = _indicatori(testo)
    if [i for i in ind["ip"]] and any(re.match(r"https?://\d", u) for u in ind["url"]):
        r["regole"].append("Suspicious_IP_URL")
        peso += 10
    r["indicatori"] = ind
    r["punteggio"] = min(100, peso)
    r["yara"] = yara(b)
    if r["yara"].get("regole"):
        r["punteggio"] = min(100, r["punteggio"] + 20)
    r["esito"] = ("pericoloso" if r["punteggio"] >= 50 else "sospetto" if r["punteggio"] >= 20 else "nessuno")
    return r


def yara(b: bytes) -> dict:
    """Regole signature-base se l'utente le ha preparate con `yara --firme`."""
    base = Path.home() / ".local/share/nexussec/tools/yara"
    regole = base / "firme.yarc"
    if not regole.exists():
        return {"stato": "assenti"}
    import shutil
    exe = shutil.which("yara")
    if not exe:
        return {"stato": "assenti"}
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b)
        nome = f.name
    try:
        os.chmod(nome, 0o400)
        p = subprocess.run([exe, "-C", "-w", "-d", "filename=x", "-d", "filepath=x", "-d", "extension=x",
                            "-d", "filetype=x", "-d", "owner=x", str(regole), nome],
                           capture_output=True, text=True, timeout=120)
        trovate = sorted({r.split()[0] for r in p.stdout.splitlines() if r.strip()})
        return {"stato": "ok", "regole": trovate[:30]}
    except (OSError, subprocess.SubprocessError):
        return {"stato": "errore"}
    finally:
        os.unlink(nome)


# ------------------------------------------------------------ analisi email
def _autenticazione(msg):
    out = {"spf": "assente", "dkim": "assente", "dmarc": "assente"}
    righe = " ".join(str(x) for x in (msg.get_all("Authentication-Results") or []))
    righe += " " + " ".join(str(x) for x in (msg.get_all("ARC-Authentication-Results") or []))
    for k in out:
        m = re.search(r"\b%s\s*=\s*(\w+)" % k, righe, re.I)
        if m:
            out[k] = m.group(1).lower()
    if out["spf"] == "assente":
        m = re.match(r"\s*(\w+)", str(msg.get("Received-SPF") or ""))
        if m:
            out["spf"] = m.group(1).lower()
    return out


def _percorso(msg):
    hop = []
    for r in reversed(msg.get_all("Received") or []):
        r = str(r)
        ips = [i for i in _RE_IP.findall(r) if _ip_pubblico(i)]
        m = re.search(r"\bfrom\s+(\S+)", r, re.I)
        hop.append({"da": (m.group(1) if m else "")[:80], "ip": ips[0] if ips else ""})
    return hop[:15]


def analizza_email(raw: bytes, nome: str = "email.eml") -> dict:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    da = str(msg.get("From") or "")
    nome_m, ind_m = email.utils.parseaddr(da)
    reale = email.utils.parseaddr(str(msg.get("Return-Path") or msg.get("Sender") or ""))[1]
    risp = email.utils.parseaddr(str(msg.get("Reply-To") or ""))[1]
    dom_m = ind_m.rsplit("@", 1)[-1].lower() if "@" in ind_m else ""
    dom_r = reale.rsplit("@", 1)[-1].lower() if "@" in reale else ""
    dom_rp = risp.rsplit("@", 1)[-1].lower() if "@" in risp else ""
    r = {"nome": os.path.basename(nome), "impronte": _impronte(raw), "oggetto": str(msg.get("Subject") or ""),
         "data": str(msg.get("Date") or ""), "mittente": da, "mittente_reale": reale, "rispondi_a": risp,
         "auth": _autenticazione(msg), "percorso": _percorso(msg), "link": [], "allegati": [], "segni": []}
    segni, peso = r["segni"], 0

    def segno(k, w, *a):
        nonlocal peso
        segni.append({"k": k, "a": [str(x) for x in a], "w": w})
        peso += w

    if dom_r and dom_m and _radice(dom_r) != _radice(dom_m):
        segno("e.reale_diverso", 15, reale, dom_m)
    if dom_rp and dom_m and _radice(dom_rp) != _radice(dom_m):
        segno("e.rispondi_diverso", 20, risp)
        if imita(dom_rp, dom_m):
            segno("e.rispondi_imita", 20, dom_rp, dom_m)
    m = re.search(r"[\w.+-]+@([\w-]+\.[\w.-]+)", nome_m or "")
    if m and _radice(m.group(1)) != _radice(dom_m):
        segno("e.nome_ingannevole", 20, nome_m)
    a = r["auth"]
    if a["spf"] in ("fail", "softfail"):
        segno("e.spf", 15, a["spf"])
    if a["dkim"] in ("fail", "none", "assente") and a["dmarc"] != "pass":
        segno("e.dkim", 5 if a["dkim"] == "assente" else 10, a["dkim"])
    if a["dmarc"] in ("fail",):
        segno("e.dmarc", 20, a["dmarc"])

    testo, html = "", ""
    for parte in msg.walk():
        if parte.is_multipart():
            continue
        fn = parte.get_filename()
        ctype = parte.get_content_type()
        if fn or (parte.get_content_disposition() == "attachment"):
            try:
                dati = parte.get_payload(decode=True) or b""
            except Exception:                            # noqa: BLE001
                dati = b""
            fa = analizza_file(dati, fn or "allegato", profondo=True)
            fa["_raw"] = dati                            # il server lo toglie prima di rispondere
            r["allegati"].append(fa)
            if fa["punteggio"] >= 20:
                peso += min(40, fa["punteggio"])
            continue
        try:
            contenuto = parte.get_content()
        except Exception:                                # noqa: BLE001
            contenuto = (parte.get_payload(decode=True) or b"").decode("latin-1", "replace")
        if ctype == "text/html":
            html += str(contenuto)
        elif ctype.startswith("text/"):
            testo += str(contenuto)

    visti = {}
    for href, anc in _RE_HREF.findall(html):
        if not href.lower().startswith("http"):
            continue
        a_txt = _RE_TAG.sub("", anc).strip()
        visti.setdefault(href, a_txt)
    for u in _RE_URL.findall(testo + " " + _RE_TAG.sub(" ", html)):
        visti.setdefault(u.rstrip(".,;'\")"), "")
    for url, anc in list(visti.items())[:60]:
        h = _host(url)
        voce = {"url": url, "dominio": h, "testo": anc[:120], "segni": []}

        def s2(k, w, *x):
            nonlocal peso
            voce["segni"].append({"k": k, "a": [str(y) for y in x], "w": w})
            peso += w
        if _RE_IP.fullmatch(h or ""):
            s2("l.ip", 20)
        if h in ACCORCIATORI:
            s2("l.accorciato", 10)
        if h.startswith("xn--") or ".xn--" in h:
            s2("l.punycode", 20)
        if "@" in url.split("//", 1)[-1].split("/", 1)[0]:
            s2("l.chiocciola", 20)
        am = re.search(r"([a-z0-9-]+\.)+[a-z]{2,}", anc.lower())
        if am and _radice(am.group(0)) != _radice(h) and "." in am.group(0):
            s2("l.testo_diverso", 25, am.group(0))
        if dom_m and imita(h, dom_m):
            s2("l.imita", 30, dom_m)
        r["link"].append(voce)

    corpo = (testo + " " + _RE_TAG.sub(" ", html) + " " + r["oggetto"]).lower()
    urg = [w for w in URGENZA if w in corpo]
    if len(urg) >= 2:
        segno("e.urgenza", 10, ", ".join(urg[:4]))
    ind = _unisci(_indicatori(testo + "\n" + html),
                  {"ip": [h["ip"] for h in r["percorso"] if h["ip"]]},
                  {"email": [x for x in (ind_m, reale, risp) if x]},
                  {"hash": [x["impronte"]["sha256"] for x in r["allegati"]]},
                  *[x.get("indicatori") for x in r["allegati"]])
    r["indicatori"] = ind
    r["punteggio"] = min(100, peso)
    r["esito"] = ("phishing" if r["punteggio"] >= 60 else "sospetta" if r["punteggio"] >= 30
                  else "pochi" if r["punteggio"] >= 10 else "nessuno")
    return r


# ------------------------------------------------------------ controlli online (facoltativi)
def online_email(r, S):
    """Eta' dei domini dei link (RDAP), posizione dei server del percorso. Solo nomi e IP."""
    inviati = {"domini": [], "ip": [], "impronte": []}
    for v in r["link"][:10]:
        d = _radice(v["dominio"])
        if not d or _RE_IP.fullmatch(d) or d in inviati["domini"]:
            continue
        inviati["domini"].append(d)
        rd = S._rdap("domain/" + d)
        nato = ""
        for ev in rd.get("events") or []:
            if ev.get("eventAction") == "registration":
                nato = (ev.get("eventDate") or "")[:10]
        if nato:
            try:
                giorni = (_dt.date.today() - _dt.date.fromisoformat(nato)).days
            except ValueError:
                giorni = None
            for x in r["link"]:
                if _radice(x["dominio"]) == d:
                    x["registrato"] = nato
                    if giorni is not None and giorni < 30:
                        x["segni"].append({"k": "l.nuovo", "a": [str(giorni)], "w": 25})
                        r["punteggio"] = min(100, r["punteggio"] + 25)
    for h in r["percorso"]:
        if h["ip"] and h["ip"] not in inviati["ip"] and len(inviati["ip"]) < 6:
            inviati["ip"].append(h["ip"])
            g = S._geoip(h["ip"])
            if g:
                h.update({"paese": g.get("country_code") or "", "lat": g.get("lat"), "lon": g.get("lon"),
                          "org": g.get("org") or ""})
    for a in r["allegati"]:
        online_file(a, S, inviati)
    r["esito"] = ("phishing" if r["punteggio"] >= 60 else "sospetta" if r["punteggio"] >= 30
                  else "pochi" if r["punteggio"] >= 10 else "nessuno")
    r["inviati"] = inviati
    return r


def online_file(r, S, inviati=None):
    """Impronta su VirusTotal SOLO se c'e' la chiave (Centro di Controllo)."""
    inviati = inviati if inviati is not None else {"domini": [], "ip": [], "impronte": []}
    try:
        from nxs_horus import fonti
        k = fonti.chiave("virustotal")
    except Exception:                                    # noqa: BLE001
        k = ""
    if k:
        h = r["impronte"]["sha256"]
        inviati["impronte"].append(h)
        try:
            d = json.loads(S._http_text("https://www.virustotal.com/api/v3/files/" + h,
                                        headers={"x-apikey": k}, timeout=15))
            a = (d.get("data") or {}).get("attributes") or {}
            st = a.get("last_analysis_stats") or {}
            nome = ((a.get("popular_threat_classification") or {}).get("suggested_threat_label") or "")
            r["noto"] = {"fonte": "VirusTotal", "maligni": st.get("malicious", 0),
                         "totale": sum(v for v in st.values() if isinstance(v, int)), "nome": nome}
            if st.get("malicious", 0) >= 3:
                r["punteggio"] = min(100, r["punteggio"] + 40)
        except Exception as e:                           # noqa: BLE001
            r["noto"] = {"fonte": "VirusTotal", "sconosciuto": "404" in str(e)}
    else:
        r["noto"] = {"fonte": "", "senza_chiave": True}
    r["esito"] = ("pericoloso" if r["punteggio"] >= 50 else "sospetto" if r["punteggio"] >= 20 else "nessuno")
    r["inviati"] = inviati
    return r


# ------------------------------------------------------------ conservazione
def conserva(raw: bytes, nome: str, tipo: str, sintesi: dict, cartella: Path) -> dict:
    """Copia del campione (sola lettura, estensione .campione: non si apre per
    sbaglio) + rapporto JSON, annotati nel registro della pratica."""
    cartella.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(raw).hexdigest()
    f = cartella / ("%s.campione" % h)
    if not f.exists():
        f.write_bytes(raw)
        os.chmod(f, 0o400)
    j = cartella / ("%s.analisi.json" % h)
    j.write_text(json.dumps(sintesi, ensure_ascii=False, indent=1))
    try:
        import sys
        sys.path.insert(0, "/usr/local/lib")
        from nxs_profiles import registro
        registro.annota("horus-analisi-" + tipo, nome=nome, sha256=h, campione=str(f),
                        esito=sintesi.get("esito"), punteggio=sintesi.get("punteggio"))
    except Exception:                                    # noqa: BLE001
        pass
    return {"campione": str(f), "rapporto": str(j), "sha256": h}


def cartella_campioni() -> Path:
    try:
        import sys
        sys.path.insert(0, "/usr/local/lib")
        from nxs_pratiche import corrente
        return Path(corrente.loot()) / "horus-analisi"
    except Exception:                                    # noqa: BLE001
        return Path.home() / "NexusSec-loot" / "horus-analisi"
