# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Reti Wi-Fi e celle telefoniche (GEOINT, 2026-12-12).

Dove si trova una rete Wi-Fi o una cella. Tre fonti di reti, due locali:

- DISCO: profili Wi-Fi salvati in un disco o un'immagine montati (Windows,
  Linux NetworkManager/wpa_supplicant, Android, macOS). Si LEGGE soltanto; le
  password salvate non si leggono ne' si mostrano (si dice solo se c'e').
- SCANSIONI: file del gadget NexusSec ESP32 (WARDRIVE.csv), CSV di WiGLE
  (anche quello esportato da Kismet), database .kismet.
- WIGLE: banca dati mondiale, con la chiave personale dell'utente (Centro di
  Controllo -> Canali dati di HORUS). Solo su richiesta esplicita.

Celle: OpenCelliD (CC BY-SA 4.0), un Paese alla volta, scaricato SOLO dopo
che l'utente ha visto la dimensione e confermato (serve la sua chiave
gratuita). Poi resta su disco e si interroga senza rete.

Mai usati: il servizio di localizzazione di Apple (vietato dai termini) e la
copia dei dati di CellMapper. Ogni ricerca richiede un motivo, che finisce nel
registro degli incarichi.

Archivio: ~/.config/nxs/horus-reti.sqlite (reti viste, per fonte) e
~/.config/nxs/horus-celle.sqlite (celle dei Paesi scaricati).
"""
from __future__ import annotations

import base64
import csv
import gzip
import io
import json
import os
import plistlib
import re
import sqlite3
import tempfile
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from configparser import ConfigParser
from pathlib import Path

CONF = Path(os.environ.get("NXS_CONF_DIR") or (Path.home() / ".config" / "nxs"))
DB_RETI = CONF / "horus-reti.sqlite"
DB_CELLE = CONF / "horus-celle.sqlite"

_LOCK = threading.Lock()
_DL = {"stato": "", "mcc": "", "fatto": 0, "totale": 0, "errore": "", "n": 0}

_MAC_RE = re.compile(r"^([0-9a-f]{2}[:-]){5}[0-9a-f]{2}$", re.I)

# Paesi piu' richiesti (MCC -> nome); gli altri si scrivono a mano col codice
PAESI = {"222": "Italia", "208": "Francia", "262": "Germania", "214": "Spagna",
         "234": "Regno Unito", "228": "Svizzera", "232": "Austria", "204": "Paesi Bassi",
         "206": "Belgio", "268": "Portogallo", "202": "Grecia", "260": "Polonia",
         "226": "Romania", "216": "Ungheria", "230": "Cechia", "219": "Croazia",
         "293": "Slovenia", "278": "Malta", "310": "Stati Uniti", "302": "Canada"}


# --------------------------------------------------------------------------
# archivio delle reti
# --------------------------------------------------------------------------
def _db():
    CONF.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_RETI), timeout=20)
    c.execute("""CREATE TABLE IF NOT EXISTS reti (
        chiave TEXT, fonte TEXT, bssid TEXT, ssid TEXT, enc TEXT, canale INTEGER,
        lat REAL, lon REAL, acc REAL, prima TEXT, ultima TEXT, origine TEXT,
        dispositivo TEXT, extra TEXT, PRIMARY KEY (chiave, fonte))""")
    c.execute("CREATE INDEX IF NOT EXISTS reti_pos ON reti(lat, lon)")
    c.execute("CREATE INDEX IF NOT EXISTS reti_ssid ON reti(ssid)")
    c.execute("""CREATE TABLE IF NOT EXISTS importazioni (
        id INTEGER PRIMARY KEY, fonte TEXT, tipo TEXT, nome TEXT, quando TEXT, n INTEGER)""")
    return c


def _norm_mac(m):
    m = (m or "").strip().lower().replace("-", ":")
    return m if _MAC_RE.match(m) else ""


def _chiave(bssid, ssid):
    return bssid or ("ssid:" + (ssid or ""))


def _salva(c, fonte, voci):
    """Unisce le voci nell'archivio (stessa rete + stessa fonte = una riga:
    tiene la posizione piu' precisa e allarga l'intervallo prima/ultima)."""
    n = 0
    for v in voci:
        bssid = _norm_mac(v.get("bssid"))
        ssid = (v.get("ssid") or "").strip()[:64]
        if not bssid and not ssid:
            continue
        k = _chiave(bssid, ssid)
        lat, lon = v.get("lat"), v.get("lon")
        if lat is not None and lon is not None and (abs(lat) < 1e-6 and abs(lon) < 1e-6):
            lat = lon = None                    # 0,0 = nessun fix GPS (ESP32)
        vec = c.execute("SELECT lat, lon, acc, prima, ultima FROM reti WHERE chiave=? AND fonte=?",
                        (k, fonte)).fetchone()
        prima, ultima = v.get("prima") or "", v.get("ultima") or v.get("prima") or ""
        acc = v.get("acc")
        if vec:
            vlat, vlon, vacc, vprima, vultima = vec
            if lat is None or (vlat is not None and acc is not None and vacc is not None and vacc < acc):
                lat, lon, acc = vlat, vlon, vacc
            prima = min(x for x in (prima, vprima) if x) if (prima or vprima) else ""
            ultima = max(ultima or "", vultima or "")
        c.execute("""INSERT OR REPLACE INTO reti VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (k, fonte, bssid, ssid, (v.get("enc") or "")[:40], v.get("canale"),
                   lat, lon, acc, prima, ultima, (v.get("origine") or "")[:200],
                   (v.get("dispositivo") or "")[:80], json.dumps(v.get("extra") or {}, ensure_ascii=False)))
        n += 1
    return n


def _registra_import(c, fonte, tipo, nome, n):
    c.execute("INSERT INTO importazioni (fonte, tipo, nome, quando, n) VALUES (?,?,?,?,?)",
              (fonte, tipo, nome[:120], time.strftime("%Y-%m-%d %H:%M"), n))


def _riga(r):
    k, fonte, bssid, ssid, enc, can, lat, lon, acc, prima, ultima, orig, disp, extra = r
    try:
        extra = json.loads(extra or "{}")
    except ValueError:
        extra = {}
    return {"chiave": k, "fonte": fonte, "bssid": bssid, "ssid": ssid, "enc": enc, "canale": can,
            "lat": lat, "lon": lon, "acc": acc, "prima": prima, "ultima": ultima,
            "origine": orig, "dispositivo": disp, "extra": extra}


# --------------------------------------------------------------------------
# 1) DISCO o IMMAGINE montati: profili Wi-Fi salvati (sola lettura)
# --------------------------------------------------------------------------
def montaggi():
    """Filesystem montati che possono essere dischi sotto analisi."""
    out = []
    try:
        for riga in open("/proc/mounts"):
            p = riga.split()
            if len(p) < 4:
                continue
            dove = p[1].replace("\\040", " ")
            if dove.startswith(("/media/", "/mnt/", "/run/media/")) and "/.modloop" not in dove:
                out.append({"percorso": dove, "fs": p[2], "sola_lettura": "ro" in p[3].split(",")})
    except OSError:
        pass
    return out


def _leggi(p, limite=4 * 1024 * 1024):
    with open(p, "rb") as f:
        return f.read(limite)


def _ts(x):
    """Data leggibile da epoch (s o ms) o datetime."""
    try:
        if hasattr(x, "strftime"):
            return x.strftime("%Y-%m-%d %H:%M")
        x = float(x)
        if x > 1e11:
            x /= 1000.0
        if x <= 0:
            return ""
        return time.strftime("%Y-%m-%d %H:%M", time.gmtime(x))
    except (TypeError, ValueError, OverflowError):
        return ""


def _win(radice, prove_add):
    out = []
    base = radice / "ProgramData" / "Microsoft" / "Wlansvc" / "Profiles" / "Interfaces"
    for p in sorted(base.glob("*/*.xml")) if base.is_dir() else []:
        try:
            dati = _leggi(p)
            prove_add(p, dati)
            x = ET.fromstring(dati)
        except (OSError, ET.ParseError):
            continue
        def trova(nome):
            for e in x.iter():
                if e.tag.rsplit("}", 1)[-1] == nome:
                    return (e.text or "").strip()
            return ""
        ssid = trova("name")
        for e in x.iter():
            if e.tag.rsplit("}", 1)[-1] == "SSID":
                for s in e:
                    if s.tag.rsplit("}", 1)[-1] == "name" and s.text:
                        ssid = s.text.strip()
        out.append({"ssid": ssid, "enc": trova("authentication"),
                    "origine": "Windows: " + str(p.relative_to(radice)),
                    "dispositivo": "Windows",
                    "extra": {"password_salvata": bool(trova("keyMaterial")),
                              "connessione": trova("connectionMode")}})
    return out


def _nm(radice, prove_add):
    out = []
    base = radice / "etc" / "NetworkManager" / "system-connections"
    for p in sorted(base.iterdir()) if base.is_dir() else []:
        try:
            dati = _leggi(p)
            prove_add(p, dati)
            cp = ConfigParser(interpolation=None, strict=False)
            cp.read_string(dati.decode("utf-8", "replace"))
        except Exception:                       # noqa: BLE001
            continue
        if not cp.has_section("wifi"):
            continue
        ssid = cp.get("wifi", "ssid", fallback="")
        bss = [b for b in (cp.get("wifi", "seen-bssids", fallback="") or "").split(";") if _norm_mac(b)]
        voce = {"ssid": ssid, "enc": cp.get("wifi-security", "key-mgmt", fallback="aperta"),
                "ultima": _ts(cp.get("connection", "timestamp", fallback="")),
                "origine": "Linux: " + str(p.relative_to(radice)), "dispositivo": "Linux",
                "extra": {"password_salvata": cp.has_option("wifi-security", "psk")}}
        if bss:
            for b in bss:
                out.append(dict(voce, bssid=b))
        else:
            out.append(voce)
    for p in list((radice / "etc" / "wpa_supplicant").glob("*.conf")) + [radice / "etc" / "wpa_supplicant.conf"]:
        if not p.is_file():
            continue
        try:
            dati = _leggi(p)
        except OSError:
            continue
        prove_add(p, dati)
        for blocco in re.findall(r"network\s*=\s*\{(.*?)\}", dati.decode("utf-8", "replace"), re.S):
            kv = dict(re.findall(r"^\s*(\w+)\s*=\s*(.+?)\s*$", blocco, re.M))
            out.append({"ssid": kv.get("ssid", "").strip('"'), "bssid": kv.get("bssid", ""),
                        "enc": kv.get("key_mgmt", ""), "origine": "Linux: " + str(p.relative_to(radice)),
                        "dispositivo": "Linux", "extra": {"password_salvata": "psk" in kv}})
    return out


def _android(radice, prove_add):
    out = []
    for rel in ("data/misc/apexdata/com.android.wifi/WifiConfigStore.xml",
                "data/misc/wifi/WifiConfigStore.xml", "misc/apexdata/com.android.wifi/WifiConfigStore.xml",
                "misc/wifi/WifiConfigStore.xml"):
        p = radice / rel
        if not p.is_file():
            continue
        try:
            dati = _leggi(p)
            prove_add(p, dati)
            x = ET.fromstring(dati)
        except (OSError, ET.ParseError):
            continue
        for rete in x.iter("Network"):
            cfg = rete.find("WifiConfiguration")
            if cfg is None:
                continue
            v = {e.get("name"): e for e in cfg}
            def s(nome):
                e = v.get(nome)
                return (e.text or "").strip().strip('"') if e is not None and e.text else ""
            stato = rete.find("NetworkStatus")
            ultima = ""
            if stato is not None:
                for e in stato:
                    if e.get("name") in ("LastConnected", "ConnectChoiceTimeStamp"):
                        ultima = _ts(e.get("value") or e.text or "") or ultima
            out.append({"ssid": s("SSID"), "bssid": s("DefaultGwMacAddress") or s("BSSID"),
                        "enc": s("ConfigKey").rsplit('"', 1)[-1] if s("ConfigKey") else "",
                        "ultima": ultima, "origine": "Android: " + rel, "dispositivo": "Android",
                        "extra": {"password_salvata": v.get("PreSharedKey") is not None and
                                  (v["PreSharedKey"].text or "") not in ("", "null"),
                                  "nota": "BSSID = router a cui il telefono si collegava"}})
    return out


def _mac(radice, prove_add):
    out = []
    p = radice / "Library" / "Preferences" / "com.apple.wifi.known-networks.plist"
    if p.is_file():
        try:
            dati = _leggi(p)
            prove_add(p, dati)
            pl = plistlib.loads(dati)
        except Exception:                       # noqa: BLE001
            pl = {}
        for k, d in (pl or {}).items():
            if not isinstance(d, dict):
                continue
            ssid = d.get("SSID")
            ssid = ssid.decode("utf-8", "replace") if isinstance(ssid, bytes) else (ssid or k.split(".", 3)[-1])
            voce = {"ssid": ssid, "enc": str(d.get("SupportedSecurityTypes") or ""),
                    "prima": _ts(d.get("AddedAt")), "ultima": _ts(d.get("JoinedByUserAt") or d.get("JoinedBySystemAt")),
                    "origine": "macOS: com.apple.wifi.known-networks.plist", "dispositivo": "macOS",
                    "extra": {}}
            bss = d.get("BSSList") or []
            if bss:
                for b in bss:
                    out.append(dict(voce, bssid=b.get("BSSID", ""),
                                    ultima=_ts(b.get("LastAssociatedAt")) or voce["ultima"]))
            else:
                out.append(voce)
    p = radice / "Library" / "Preferences" / "SystemConfiguration" / "com.apple.airport.preferences.plist"
    if p.is_file():
        try:
            dati = _leggi(p)
            prove_add(p, dati)
            pl = plistlib.loads(dati)
        except Exception:                       # noqa: BLE001
            pl = {}
        for d in ((pl or {}).get("KnownNetworks") or {}).values():
            out.append({"ssid": d.get("SSIDString", ""), "enc": d.get("SecurityType", ""),
                        "ultima": _ts(d.get("LastConnected")), "bssid": "",
                        "origine": "macOS: com.apple.airport.preferences.plist", "dispositivo": "macOS",
                        "extra": {}})
    return out


def importa_disco(percorso, etichetta="", registra=None):
    """Legge i profili Wi-Fi da un disco o un'immagine MONTATI. Nessuna scrittura."""
    radice = Path(percorso or "").resolve()
    if not radice.is_dir():
        return {"error": "cartella non trovata: monta prima il disco (Gestione dischi, sola lettura)"}
    if str(radice) in ("/", "/home", "/root") or str(radice).startswith(("/proc", "/sys", "/dev")):
        return {"error": "scegli il punto di montaggio del disco da analizzare, non il sistema in uso"}

    def prove_add(p, dati):
        if registra:
            try:
                registra("file", "file://" + str(p), dati)
            except Exception:                   # noqa: BLE001
                pass
    voci = []
    # anche dentro una sottocartella comune (es. immagine con la partizione in /mnt/x/Windows...)
    candidati = [radice] + [d for d in radice.iterdir() if d.is_dir()][:20]
    for r in candidati:
        for f in (_win, _nm, _android, _mac):
            try:
                voci += f(r, prove_add)
            except OSError:
                pass
        if voci:
            break
    fonte = "disco:" + (etichetta or radice.name or str(radice))[:40]
    with _LOCK:
        c = _db()
        n = _salva(c, fonte, voci)
        _registra_import(c, fonte, "disco", str(radice), n)
        c.commit()
        c.close()
    disp = sorted({v.get("dispositivo") for v in voci if v.get("dispositivo")})
    return {"fonte": fonte, "n": n, "dispositivi": disp, "voci": voci[:500]}


# --------------------------------------------------------------------------
# 2) SCANSIONI: ESP32 NexusSec, CSV WiGLE (anche da Kismet), database .kismet
# --------------------------------------------------------------------------
def _csv_voci(testo, nome):
    righe = testo.splitlines()
    if righe and righe[0].startswith("WigleWifi"):
        righe = righe[1:]                       # riga d'intestazione del formato WiGLE
    rd = csv.DictReader(io.StringIO("\n".join(righe)))
    campi = [c.strip() for c in (rd.fieldnames or [])]
    out = []
    if {"BSSID", "SSID", "Lat", "Lon"} <= set(campi):          # gadget NexusSec ESP32
        for r in rd:
            try:
                lat, lon = float(r.get("Lat") or 0), float(r.get("Lon") or 0)
            except ValueError:
                lat = lon = 0.0
            out.append({"bssid": r.get("BSSID"), "ssid": r.get("SSID"), "enc": r.get("Enc"),
                        "canale": _int(r.get("Channel")), "lat": lat, "lon": lon, "acc": None,
                        "origine": nome, "dispositivo": "NexusSec ESP32",
                        "extra": {"rssi": _int(r.get("RSSI"))}})
        return out, "esp32"
    if {"MAC", "SSID", "CurrentLatitude", "CurrentLongitude"} <= set(campi):   # WiGLE / Kismet
        for r in rd:
            if (r.get("Type") or "WIFI").upper() not in ("WIFI", "WI-FI"):
                continue
            try:
                lat, lon = float(r.get("CurrentLatitude") or 0), float(r.get("CurrentLongitude") or 0)
                acc = float(r.get("AccuracyMeters") or 0) or None
            except ValueError:
                lat = lon = 0.0
                acc = None
            quando = (r.get("FirstSeen") or "")[:16]
            out.append({"bssid": r.get("MAC"), "ssid": r.get("SSID"), "enc": r.get("AuthMode"),
                        "canale": _int(r.get("Channel")), "lat": lat, "lon": lon, "acc": acc,
                        "prima": quando, "ultima": quando, "origine": nome, "dispositivo": "scansione (CSV WiGLE)",
                        "extra": {"rssi": _int(r.get("RSSI"))}})
        return out, "wigle-csv"
    return [], ""


def _int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def _kismet(dati, nome):
    out = []
    with tempfile.NamedTemporaryFile(suffix=".kismet", delete=False) as t:
        t.write(dati)
        tmp = t.name
    try:
        c = sqlite3.connect("file:%s?mode=ro" % tmp, uri=True)
        for first, last, mac, lat, lon, typ, dev in c.execute(
                "SELECT first_time, last_time, devmac, avg_lat, avg_lon, type, device FROM devices"):
            if "AP" not in (typ or "") and "Wi-Fi" not in (typ or ""):
                continue
            try:
                d = json.loads(dev) if isinstance(dev, (str, bytes)) else {}
            except ValueError:
                d = {}
            ssid = d.get("kismet.device.base.name") or d.get("kismet.device.base.commonname") or ""
            if ssid == mac:
                ssid = ""
            out.append({"bssid": mac, "ssid": ssid, "enc": d.get("kismet.device.base.crypt") or "",
                        "canale": _int(d.get("kismet.device.base.channel")),
                        "lat": lat or None, "lon": lon or None, "acc": None,
                        "prima": _ts(first), "ultima": _ts(last), "origine": nome, "dispositivo": "Kismet",
                        "extra": {}})
        c.close()
    finally:
        os.unlink(tmp)
    return out


def importa_file(nome, dati_b64):
    try:
        dati = base64.b64decode(dati_b64 or "")
    except (ValueError, TypeError):
        return {"error": "file non leggibile"}
    nome = os.path.basename(nome or "scansione")[:120]
    if dati[:2] == b"\x1f\x8b":
        try:
            dati = gzip.decompress(dati)
        except OSError:
            return {"error": "archivio gzip rovinato"}
    if dati[:16] == b"SQLite format 3\x00":
        voci, tipo = _kismet(dati, nome), "kismet"
    else:
        voci, tipo = _csv_voci(dati.decode("utf-8", "replace"), nome)
    if not tipo:
        return {"error": "formato non riconosciuto: servono WARDRIVE.csv (ESP32), CSV di WiGLE o .kismet"}
    fonte = "scansione:" + nome[:40]
    with _LOCK:
        c = _db()
        n = _salva(c, fonte, voci)
        _registra_import(c, fonte, tipo, nome, n)
        c.commit()
        c.close()
    con_pos = sum(1 for v in voci if v.get("lat") and v.get("lon"))
    return {"fonte": fonte, "tipo": tipo, "n": n, "con_posizione": con_pos}


# --------------------------------------------------------------------------
# 3) WiGLE (chiave personale)
# --------------------------------------------------------------------------
def _wigle_auth(k):
    k = (k or "").strip()
    if ":" in k:                                # «nome API:token»
        k = base64.b64encode(k.encode()).decode()
    return {"Authorization": "Basic " + k, "Accept": "application/json"}


def wigle(fetch, chiave, q):
    """Cerca su WiGLE per BSSID (esatto) o SSID (esatto). Restituisce voci."""
    mac = _norm_mac(q)
    par = {"netid": mac} if mac else {"ssid": q}
    par["resultsPerPage"] = 50
    d = fetch("https://api.wigle.net/api/v2/network/search?" + urllib.parse.urlencode(par),
              headers=_wigle_auth(chiave), timeout=40)
    if not d.get("success", True) and d.get("message"):
        raise RuntimeError("WiGLE: " + str(d.get("message"))[:160])
    out = []
    for r in d.get("results") or []:
        luogo = ", ".join(x for x in (r.get("road"), r.get("city"), r.get("country")) if x)
        out.append({"bssid": r.get("netid"), "ssid": r.get("ssid"), "enc": r.get("encryption"),
                    "canale": r.get("channel"), "lat": r.get("trilat"), "lon": r.get("trilong"),
                    "acc": None, "prima": (r.get("firsttime") or "")[:16].replace("T", " "),
                    "ultima": (r.get("lasttime") or r.get("lastupdt") or "")[:16].replace("T", " "),
                    "origine": "WiGLE", "dispositivo": "", "extra": {"luogo": luogo}})
    return out, d.get("totalResults")


# --------------------------------------------------------------------------
# ricerca (locale + WiGLE facoltativo) e livello della mappa
# --------------------------------------------------------------------------
def cerca(q, motivo, fetch=None, chiave_wigle="", usa_wigle=False):
    q = (q or "").strip()
    motivo = (motivo or "").strip()
    if len(q) < 2:
        return {"error": "scrivi il nome della rete (SSID) o il suo indirizzo (BSSID)"}
    if len(motivo) < 4:
        return {"error": "il motivo della ricerca è obbligatorio"}
    note = []
    if usa_wigle and chiave_wigle and fetch:
        try:
            voci, tot = wigle(fetch, chiave_wigle, q)
            with _LOCK:
                c = _db()
                _salva(c, "WiGLE", voci)
                c.commit()
                c.close()
            note.append("WiGLE: %d risultati%s" % (len(voci), " su %s" % tot if tot and tot != len(voci) else ""))
        except Exception as e:                  # noqa: BLE001
            msg = str(e)
            if "401" in msg or "403" in msg:
                msg = "chiave WiGLE rifiutata (Centro di Controllo → Canali dati di HORUS)"
            elif "429" in msg:
                msg = "WiGLE: limite giornaliero di ricerche raggiunto, riprova domani"
            note.append(msg[:200])
    elif usa_wigle:
        note.append("WiGLE non usato: manca la chiave (Centro di Controllo → Canali dati di HORUS)")
    reti = vista(q)
    try:
        from nxs_profiles import registro
        registro.annota("horus-reti-wifi", motivo=motivo, dati={"ricerca": q, "wigle": bool(usa_wigle)})
    except Exception:                           # noqa: BLE001 - il registro non blocca mai
        pass
    return {"q": q, "motivo": motivo, "reti": reti, "note": note, "quando": time.strftime("%Y-%m-%d %H:%M")}


def vista(q):
    """Reti dell'archivio locale che corrispondono a q, raggruppate per rete."""
    mac = _norm_mac(q)
    with _LOCK:
        c = _db()
        if mac:
            righe = c.execute("SELECT * FROM reti WHERE bssid=?", (mac,)).fetchall()
        else:
            righe = c.execute("SELECT * FROM reti WHERE ssid = ? COLLATE NOCASE OR ssid LIKE ? LIMIT 400",
                              (q, "%" + q.replace("%", "") + "%")).fetchall()
        c.close()
    gruppi = {}
    for r in map(_riga, righe):
        g = gruppi.setdefault(r["chiave"], {"bssid": r["bssid"], "ssid": r["ssid"], "avvistamenti": []})
        if r["ssid"] and not g["ssid"]:
            g["ssid"] = r["ssid"]
        g["avvistamenti"].append(r)
    out = []
    for g in gruppi.values():
        pos = [a for a in g["avvistamenti"] if a["lat"] is not None]
        migliore = min(pos, key=lambda a: a["acc"] if a["acc"] is not None else 50) if pos else None
        g["lat"] = migliore["lat"] if migliore else None
        g["lon"] = migliore["lon"] if migliore else None
        g["acc"] = migliore["acc"] if migliore else None
        g["ultima"] = max((a["ultima"] or "" for a in g["avvistamenti"]), default="")
        g["enc"] = next((a["enc"] for a in g["avvistamenti"] if a["enc"]), "")
        g["fonti"] = sorted({a["fonte"] for a in g["avvistamenti"]})
        g["esatta"] = bool(mac) or (g["ssid"] or "").lower() == q.lower()
        out.append(g)
    out.sort(key=lambda g: (not g["esatta"], g["lat"] is None, g["ssid"] or ""))
    return out[:200]


def livello_wifi(bbox):
    """Reti con posizione nel riquadro visibile (massimo 3000)."""
    if not bbox:
        return {"type": "FeatureCollection", "features": [], "hint": "avvicinati sulla mappa"}
    lamin, lomin, lamax, lomax = bbox
    if (lamax - lamin) * (lomax - lomin) > 400:
        return {"type": "FeatureCollection", "features": [],
                "hint": "Avvicinati sulla mappa per vedere le reti Wi-Fi"}
    with _LOCK:
        c = _db()
        righe = c.execute("SELECT * FROM reti WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ? LIMIT 3000",
                          (lamin, lamax, lomin, lomax)).fetchall()
        c.close()
    feats = {}
    for r in map(_riga, righe):
        f = feats.get(r["chiave"])
        if f:
            p = f["properties"]
            p["_fonti"].append(r["fonte"])
            if r["acc"] is not None and (p["acc"] is None or r["acc"] < p["acc"]):
                f["geometry"]["coordinates"] = [r["lon"], r["lat"]]
                p["acc"] = r["acc"]
            p["ultima"] = max(p["ultima"] or "", r["ultima"] or "")
            p["enc"] = p["enc"] or r["enc"]
            continue
        feats[r["chiave"]] = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                              "properties": {"t": r["ssid"] or "(rete nascosta)", "bssid": r["bssid"],
                                             "_fonti": [r["fonte"]], "enc": r["enc"], "ultima": r["ultima"],
                                             "acc": r["acc"], "r": 4, "wifi": 1}}
    out = []
    for f in feats.values():
        p = f["properties"]
        p["rows"] = [["BSSID", p.pop("bssid") or ""], ["Cifratura", p.pop("enc") or ""],
                     ["Vista l'ultima volta", p.pop("ultima") or ""],
                     ["Precisione", ("circa %d m" % p["acc"]) if p.get("acc") else ""],
                     ["Fonti", ", ".join(sorted(set(p.pop("_fonti"))))]]
        p.pop("acc", None)
        out.append(f)
    return {"type": "FeatureCollection", "features": out}


# --------------------------------------------------------------------------
# celle (OpenCelliD)
# --------------------------------------------------------------------------
def _dbc():
    CONF.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_CELLE), timeout=30)
    c.execute("""CREATE TABLE IF NOT EXISTS celle (radio TEXT, mcc INTEGER, mnc INTEGER, lac INTEGER,
        cid INTEGER, lat REAL, lon REAL, raggio INTEGER, campioni INTEGER, agg TEXT)""")
    c.execute("CREATE INDEX IF NOT EXISTS celle_pos ON celle(lat, lon)")
    c.execute("CREATE INDEX IF NOT EXISTS celle_id ON celle(mcc, mnc, lac, cid)")
    c.execute("CREATE TABLE IF NOT EXISTS paesi (mcc TEXT PRIMARY KEY, quando TEXT, n INTEGER)")
    return c


def _url_paese(chiave, mcc):
    return ("https://opencellid.org/ocid/downloads?token=%s&type=mcc&file=%s.csv.gz"
            % (urllib.parse.quote(chiave), urllib.parse.quote(mcc)))


def paesi_scaricati():
    if not DB_CELLE.exists():
        return []
    c = _dbc()
    r = [{"mcc": m, "nome": PAESI.get(m, "MCC " + m), "quando": q, "n": n}
         for m, q, n in c.execute("SELECT mcc, quando, n FROM paesi ORDER BY mcc")]
    c.close()
    return r


def celle_info(opener, chiave, mcc):
    """Dimensione del file del Paese PRIMA di scaricarlo (richiesta HEAD)."""
    if not re.fullmatch(r"\d{3}", mcc or ""):
        return {"error": "codice del Paese (MCC) non valido: tre cifre, es. 222 per l'Italia"}
    if not chiave:
        return {"error": "serve la chiave gratuita di OpenCelliD (Centro di Controllo → Canali dati di HORUS)",
                "canale": "opencellid"}
    import urllib.request
    req = urllib.request.Request(_url_paese(chiave, mcc), method="HEAD",
                                 headers={"User-Agent": "NexusSec-HORUS"})
    try:
        with opener().open(req, timeout=30) as r:
            n = int(r.headers.get("Content-Length") or 0)
            tipo = r.headers.get("Content-Type", "")
    except Exception as e:                      # noqa: BLE001
        return {"error": "OpenCelliD non risponde: %s" % str(e)[:120]}
    if "html" in tipo or "json" in tipo:
        return {"error": "OpenCelliD non dà il file: chiave non valida o limite giornaliero di download raggiunto"}
    return {"mcc": mcc, "nome": PAESI.get(mcc, "MCC " + mcc), "byte": n or None}


def celle_scarica(opener, chiave, mcc):
    if _DL["stato"] == "in corso":
        return {"error": "c'è già un download in corso"}
    info = celle_info(opener, chiave, mcc)
    if info.get("error"):
        return info
    _DL.update(stato="in corso", mcc=mcc, fatto=0, totale=info.get("byte") or 0, errore="", n=0)
    threading.Thread(target=_scarica, args=(opener, chiave, mcc), daemon=True).start()
    return {"ok": True}


def _scarica(opener, chiave, mcc):
    import urllib.request
    tmp = DB_CELLE.with_suffix(".parte.gz")
    try:
        req = urllib.request.Request(_url_paese(chiave, mcc), headers={"User-Agent": "NexusSec-HORUS"})
        with opener().open(req, timeout=120) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(256 * 1024)
                if not b:
                    break
                f.write(b)
                _DL["fatto"] += len(b)
        n = importa_celle(tmp, mcc)
        _DL.update(stato="fatto", n=n)
    except Exception as e:                      # noqa: BLE001
        _DL.update(stato="errore", errore=str(e)[:200])
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def importa_celle(percorso_gz, mcc):
    """CSV OpenCelliD: radio,mcc,net,area,cell,unit,lon,lat,range,samples,changeable,created,updated,averageSignal."""
    c = _dbc()
    c.execute("DELETE FROM celle WHERE mcc=?", (int(mcc),))
    n = 0
    lotto = []
    with gzip.open(percorso_gz, "rt", encoding="utf-8", errors="replace") as f:
        for r in csv.reader(f):
            if not r or r[0] == "radio" or len(r) < 13:
                continue
            try:
                lotto.append((r[0], int(r[1]), int(r[2]), int(r[3]), int(r[4]), float(r[7]), float(r[6]),
                              int(float(r[8] or 0)), int(float(r[9] or 0)), _ts(r[12])[:10]))
            except ValueError:
                continue
            if len(lotto) >= 20000:
                c.executemany("INSERT INTO celle VALUES (?,?,?,?,?,?,?,?,?,?)", lotto)
                n += len(lotto)
                lotto = []
    if lotto:
        c.executemany("INSERT INTO celle VALUES (?,?,?,?,?,?,?,?,?,?)", lotto)
        n += len(lotto)
    c.execute("INSERT OR REPLACE INTO paesi VALUES (?,?,?)", (mcc, time.strftime("%Y-%m-%d %H:%M"), n))
    c.commit()
    c.close()
    return n


def stato_download():
    return dict(_DL)


def celle_vicine(lat, lon, km=1.5, limite=30):
    if lat is None or lon is None or not DB_CELLE.exists():
        return []
    dl = km / 111.0
    dlo = km / (111.0 * max(0.2, abs(__import__("math").cos(lat * 3.14159 / 180))))
    c = _dbc()
    righe = c.execute("""SELECT radio, mcc, mnc, lac, cid, lat, lon, raggio, campioni, agg FROM celle
        WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ? LIMIT ?""",
                      (lat - dl, lat + dl, lon - dlo, lon + dlo, limite)).fetchall()
    c.close()
    return [_cella(r) for r in righe]


def _cella(r):
    radio, mcc, mnc, lac, cid, lat, lon, raggio, campioni, agg = r
    return {"radio": {"LTE": "4G", "NR": "5G", "UMTS": "3G", "GSM": "2G", "CDMA": "2G"}.get(radio, radio),
            "mcc": mcc, "mnc": mnc, "lac": lac, "cid": cid, "lat": lat, "lon": lon,
            "raggio": raggio, "campioni": campioni, "agg": agg}


def cella(fetch, chiave, mcc, mnc, lac, cid):
    """Una cella: prima l'archivio locale, poi (con chiave) l'API OpenCelliD."""
    try:
        mcc, mnc, lac, cid = int(mcc), int(mnc), int(lac), int(cid)
    except (TypeError, ValueError):
        return {"error": "servono quattro numeri: MCC, MNC, LAC (o TAC) e ID della cella"}
    if DB_CELLE.exists():
        c = _dbc()
        r = c.execute("""SELECT radio, mcc, mnc, lac, cid, lat, lon, raggio, campioni, agg FROM celle
            WHERE mcc=? AND mnc=? AND lac=? AND cid=?""", (mcc, mnc, lac, cid)).fetchone()
        c.close()
        if r:
            return dict(_cella(r), fonte="OpenCelliD (archivio locale)")
    if not chiave:
        return {"error": "cella non presente nell'archivio locale: scarica il Paese o metti la chiave OpenCelliD"}
    d = fetch("https://opencellid.org/cell/get?" + urllib.parse.urlencode(
        {"key": chiave, "mcc": mcc, "mnc": mnc, "lac": lac, "cellid": cid, "format": "json"}), timeout=30)
    if not d or d.get("error") or d.get("lat") is None:
        return {"error": "OpenCelliD non conosce questa cella" + (": " + str(d.get("error"))[:80] if d.get("error") else "")}
    return {"radio": d.get("radio") or "", "mcc": mcc, "mnc": mnc, "lac": lac, "cid": cid,
            "lat": d.get("lat"), "lon": d.get("lon"), "raggio": d.get("range"), "campioni": d.get("samples"),
            "agg": "", "fonte": "OpenCelliD (API)"}


def livello_celle(bbox):
    if not DB_CELLE.exists():
        return {"type": "FeatureCollection", "features": [],
                "hint": "Nessun Paese scaricato: GEOINT → Reti Wi-Fi e celle telefoniche"}
    if not bbox:
        return {"type": "FeatureCollection", "features": [], "hint": "avvicinati sulla mappa"}
    lamin, lomin, lamax, lomax = bbox
    if (lamax - lamin) * (lomax - lomin) > 1.0:
        return {"type": "FeatureCollection", "features": [],
                "hint": "Avvicinati sulla mappa (livello città) per vedere le celle"}
    c = _dbc()
    righe = c.execute("""SELECT radio, mcc, mnc, lac, cid, lat, lon, raggio, campioni, agg FROM celle
        WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ? LIMIT 2500""", (lamin, lamax, lomin, lomax)).fetchall()
    c.close()
    feats = []
    for r in map(_cella, righe):
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                      "properties": {"t": "Cella %s" % r["radio"], "ring": 1, "r": 5, "c": "#b77cff",
                                     "rows": [["Rete", "%s-%s" % (r["mcc"], r["mnc"])], ["LAC/TAC", r["lac"]],
                                              ["ID cella", r["cid"]], ["Raggio stimato", "%s m" % r["raggio"]],
                                              ["Misure", r["campioni"]], ["Aggiornata", r["agg"]],
                                              ["Fonte", "OpenCelliD (CC BY-SA 4.0)"]]}})
    return {"type": "FeatureCollection", "features": feats}


def stato(chiave_wigle, chiave_ocid):
    n = imp = 0
    importazioni = []
    if DB_RETI.exists():
        with _LOCK:
            c = _db()
            n = c.execute("SELECT COUNT(DISTINCT chiave) FROM reti").fetchone()[0]
            importazioni = [{"fonte": f, "tipo": t, "nome": nm, "quando": q, "n": k} for f, t, nm, q, k in
                            c.execute("SELECT fonte, tipo, nome, quando, n FROM importazioni ORDER BY id DESC LIMIT 20")]
            c.close()
    return {"wigle": bool(chiave_wigle), "opencellid": bool(chiave_ocid), "reti": n,
            "importazioni": importazioni, "paesi": paesi_scaricati(), "montaggi": montaggi(),
            "download": stato_download(), "elenco_paesi": PAESI}


def dimentica(fonte):
    """Toglie dall'archivio le reti di una fonte (es. un disco non piu' in esame)."""
    with _LOCK:
        c = _db()
        n = c.execute("DELETE FROM reti WHERE fonte=?", (fonte,)).rowcount
        c.execute("DELETE FROM importazioni WHERE fonte=?", (fonte,))
        c.commit()
        c.close()
    return {"ok": True, "n": n}
