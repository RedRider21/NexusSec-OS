# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Cancellazione certificata dei dischi (NIST SP 800-88 rev. 1) - senza GTK.

Due meta' separate:
- lato UTENTE (finestra/CLI): `candidati()` elenca SOLO i dischi cancellabili
  (mai quello di avvio della live, la persistenza, dischi con partizioni
  montate o in swap), `metodi(disco)` propone i metodi, `attestato()` scrive
  l'attestato (HTML + JSON + SHA-256, firma Ed25519 della postazione se c'e'
  openssl) e lo annota nel registro degli incarichi.
- lato ROOT (`nxs-cancella-disco`, lanciato con doas): `esegui()` RIPETE tutti
  i controlli (il disco puo' essere cambiato fra la scelta e il clic), confronta
  il numero di serie scritto dall'operatore, preleva un campione prima, cancella,
  verifica a campione e stampa l'esito come riga `ESITO {json}`. Non scrive file.

Metodi e livello NIST:
  sovrascrittura   zeri su tutto il disco               Clear
  ata              ATA Secure Erase (hdparm, solo SATA)  Purge
  ata-enhanced     ATA Enhanced Secure Erase             Purge
  nvme             NVMe Format con Secure Erase (SES=1)  Purge
Sugli SSD la sola sovrascrittura NON raggiunge le celle di riserva: e' Clear,
e l'attestato lo dice.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import time

BLOCCO = 4 * 1024 * 1024            # scrittura a blocchi da 4 MiB
CAMPIONE = 1024 * 1024              # un campione = 1 MiB
PASSWORD_ATA = "NXS"                # password temporanea per Secure Erase (va scritta nell'attestato)
_COLONNE = "NAME,PATH,SIZE,TYPE,MODEL,SERIAL,ROTA,TRAN,RM,RO,MOUNTPOINT,LABEL,FSTYPE"
LIVELLO = {"sovrascrittura": "Clear", "ata": "Purge", "ata-enhanced": "Purge", "nvme": "Purge"}


# ------------------------------------------------------------------ elenco
def _lsblk_json():
    """lsblk -J -b (da root se possibile: nella live da utente mancano etichette)."""
    args = ["lsblk", "-J", "-b", "-o", _COLONNE]
    prove = [args]
    if os.geteuid() != 0 and shutil.which("doas"):
        prove.insert(0, ["doas", "-n"] + args)
    for a in prove:
        try:
            r = subprocess.run(a, capture_output=True, text=True, timeout=20)
            if r.returncode == 0 and r.stdout.strip():
                return json.loads(r.stdout).get("blockdevices", [])
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
    return []


def _tutti(d):
    out = [d]
    for c in d.get("children") or []:
        out += _tutti(c)
    return out


def _swap_attivi():
    try:
        with open("/proc/swaps") as f:
            return {r.split()[0] for r in f.read().splitlines()[1:] if r.strip()}
    except OSError:
        return set()


def _montati():
    """Device montati secondo il kernel (non solo lsblk): anche i loop delle
    partizioni del disco di avvio (nxs-partdev)."""
    out = set()
    try:
        with open("/proc/mounts") as f:
            for r in f:
                out.add(r.split()[0])
    except OSError:
        pass
    return out


def _disco_dei_loop():
    """Dischi che fanno da supporto a un loop attivo (es. squashfs/modloop della
    live, partizioni del disco di avvio montate via loop)."""
    out = set()
    base = "/sys/block"
    try:
        for n in os.listdir(base):
            if not n.startswith("loop"):
                continue
            try:
                with open(os.path.join(base, n, "loop", "backing_file")) as f:
                    bf = f.read().strip()
            except OSError:
                continue
            if bf.startswith("/dev/"):
                out.add(bf)
            else:                                   # file dentro un supporto montato
                out.add(_device_di_file(bf))
    except OSError:
        pass
    out.discard("")
    return out


def _device_di_file(percorso):
    """Device del filesystem che contiene un file (da /proc/mounts, prefisso piu' lungo)."""
    migliore, dev = "", ""
    try:
        with open("/proc/mounts") as f:
            for r in f:
                p = r.split()
                if len(p) >= 2 and percorso.startswith(p[1].rstrip("/") + "/") and len(p[1]) > len(migliore):
                    migliore, dev = p[1], p[0]
    except OSError:
        pass
    return dev


def motivo_escluso(d, montati=None, swap=None, loopdev=None):
    """'' se il disco si puo' cancellare, altrimenti il motivo (chiave i18n dk.wipe.no.*)."""
    if d.get("type") != "disk":
        return "tipo"
    nome = d.get("name", "")
    if re.match(r"^(loop|zram|sr|ram|fd|md|dm-)", nome):
        return "tipo"
    if str(d.get("ro", "")).lower() in ("1", "true"):
        return "solalettura"
    montati = _montati() if montati is None else montati
    swap = _swap_attivi() if swap is None else swap
    loopdev = _disco_dei_loop() if loopdev is None else loopdev
    for n in _tutti(d):
        if n.get("label") in ("NXSDATA", "NXSCRYPT"):
            return "persistenza"
        p = n.get("path") or "/dev/" + n.get("name", "")
        if n.get("mountpoint") or p in montati or p in swap:
            return "montato"
        if p in loopdev:
            return "sistema"
        if n.get("fstype") in ("iso9660", "squashfs"):
            return "sistema"
    return ""


def _tipo(d):
    tran = (d.get("tran") or "").lower()
    rota = str(d.get("rota", "")).lower() in ("1", "true")
    nome = d.get("name", "")
    if nome.startswith("nvme"):
        return "nvme"
    if tran == "usb" or str(d.get("rm", "")).lower() in ("1", "true"):
        return "usb"
    if nome.startswith("mmcblk"):
        return "sd"
    return "hdd" if rota else "ssd"


def candidati(tutti=False):
    """Dischi interi con dati utili per la finestra. Con tutti=True anche quelli
    esclusi (con il motivo), per spiegare perche' non compaiono."""
    montati, swap, loopdev = _montati(), _swap_attivi(), _disco_dei_loop()
    out = []
    for d in _lsblk_json():
        if d.get("type") != "disk":
            continue
        m = motivo_escluso(d, montati, swap, loopdev)
        if m and not tutti:
            continue
        try:
            size = int(d.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        out.append({"path": d.get("path") or "/dev/" + d["name"], "nome": d.get("name", ""),
                    "modello": (d.get("model") or "").strip(), "seriale": (d.get("serial") or "").strip(),
                    "byte": size, "tipo": _tipo(d), "tran": (d.get("tran") or "").lower(),
                    "escluso": m})
    return out


def metodi(disco):
    """Metodi proposti per un disco, il primo e' il consigliato."""
    t = disco["tipo"]
    if t == "nvme":
        return ["nvme", "sovrascrittura"]
    if t == "ssd" and disco.get("tran") == "sata":
        return ["ata-enhanced", "ata", "sovrascrittura"]
    if t == "hdd" and disco.get("tran") == "sata":
        return ["sovrascrittura", "ata"]
    return ["sovrascrittura"]


def serve_pacchetto(metodo):
    """Pacchetto apk necessario (non e' nella live: si installa su richiesta)."""
    if metodo.startswith("ata"):
        return "" if _hdparm_vero() else "hdparm"
    if metodo == "nvme":
        return "" if shutil.which("nvme") else "nvme-cli"
    return ""


def _hdparm_vero():
    """hdparm completo (il busybox non sa fare --security-erase)."""
    p = shutil.which("hdparm")
    return bool(p) and not os.path.realpath(p).endswith("busybox")


# ------------------------------------------------------------------ lato root
def _stampa(*a):
    print(*a, flush=True)


def _campioni(size, perc, seme):
    """Posizioni (multipli di 1 MiB) da leggere: prima e ultima sempre, poi a caso."""
    if size < CAMPIONE:
        return [0]
    n_max = size // CAMPIONE
    n = max(2, int(n_max * perc / 100.0))
    rnd = random.Random(seme)
    scelti = {0, n_max - 1}
    while len(scelti) < min(n, n_max):
        scelti.add(rnd.randrange(n_max))
    return sorted(x * CAMPIONE for x in scelti)


def _leggi(fd, pos, n=CAMPIONE):
    os.lseek(fd, pos, os.SEEK_SET)
    buf = b""
    while len(buf) < n:
        b = os.read(fd, n - len(buf))
        if not b:
            break
        buf += b
    return buf


def _svuota_cache(fd=None):
    try:
        if fd is not None:
            os.fsync(fd)
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    except OSError:
        pass
    try:
        with open("/proc/sys/vm/drop_caches", "w") as f:
            f.write("1\n")
    except OSError:
        pass


def _sovrascrivi(path, size):
    zeri = bytes(BLOCCO)
    fd = os.open(path, os.O_WRONLY)
    scritti, ultimo, t0 = 0, -1, time.time()
    try:
        while scritti < size:
            n = min(BLOCCO, size - scritti)
            os.write(fd, zeri[:n])
            scritti += n
            perc = int(scritti * 100 / size)
            if perc != ultimo:
                ultimo = perc
                vel = scritti / max(0.1, time.time() - t0) / 1048576
                _stampa("AVANZ %d %.0f" % (perc, vel))
            if scritti % (256 * BLOCCO) == 0:
                os.fsync(fd)
        os.fsync(fd)
        _svuota_cache(fd)
    finally:
        os.close(fd)


def _ata(path, enhanced):
    info = subprocess.run(["hdparm", "-I", path], capture_output=True, text=True).stdout
    sic = info.split("Security:", 1)[-1][:800]
    if "supported" not in sic or "not\tsupported" in sic:
        raise RuntimeError("ata-non-supportato")
    if re.search(r"\n\s*frozen", sic) and "not\tfrozen" not in sic and "not frozen" not in sic:
        raise RuntimeError("ata-frozen")
    if enhanced and "not\tsupported: enhanced erase" in sic:
        raise RuntimeError("ata-enhanced-non-supportato")
    _stampa("PASSO ata-password")
    r = subprocess.run(["hdparm", "--user-master", "u", "--security-set-pass", PASSWORD_ATA, path],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ata-password: " + (r.stderr or r.stdout).strip()[-200:])
    _stampa("PASSO ata-erase")
    cmd = ["hdparm", "--user-master", "u",
           "--security-erase-enhanced" if enhanced else "--security-erase", PASSWORD_ATA, path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ata-erase: " + (r.stderr or r.stdout).strip()[-200:])
    _stampa("AVANZ 100 0")


def _nvme(path):
    _stampa("PASSO nvme-format")
    r = subprocess.run(["nvme", "format", path, "--ses=1", "--force"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("nvme-format: " + (r.stderr or r.stdout).strip()[-200:])
    _stampa("AVANZ 100 0")


def _hpa(path):
    """Area nascosta HPA (solo con hdparm completo): 'si', 'no' o ''."""
    if not _hdparm_vero():
        return ""
    out = subprocess.run(["hdparm", "-N", path], capture_output=True, text=True).stdout
    if "HPA is enabled" in out:
        return "si"
    if "HPA is disabled" in out:
        return "no"
    return ""


def esegui(path, seriale_digitato, metodo, perc_verifica=1.0, finto=False):
    """Lato ROOT. Ritorna il dict dell'esito (stampato anche come ESITO {json}).
    finto=True (solo collaudo, file immagine): salta i controlli sui device."""
    esito = {"disco": path, "metodo": metodo, "livello": LIVELLO.get(metodo, ""),
             "inizio": _dt.datetime.now().isoformat(timespec="seconds"), "ok": False}
    if finto:
        size = os.path.getsize(path)
        info = {"modello": "file di collaudo", "seriale": seriale_digitato, "byte": size, "tipo": "file"}
    else:
        if not re.match(r"^/dev/[A-Za-z0-9]+$", path):
            raise RuntimeError("percorso-non-valido")
        d = next((x for x in candidati(tutti=True) if x["path"] == path), None)
        if d is None:
            raise RuntimeError("disco-sparito")
        if d["escluso"]:
            raise RuntimeError("escluso:" + d["escluso"])
        if not d["seriale"] or d["seriale"] != seriale_digitato.strip():
            raise RuntimeError("seriale-diverso")
        if metodo not in metodi(d):
            raise RuntimeError("metodo-non-adatto")
        info, size = d, d["byte"]
        esito["hpa"] = _hpa(path)
    esito.update(modello=info["modello"], seriale=info["seriale"], byte=size, tipo=info["tipo"])

    seme = random.SystemRandom().randrange(1 << 30)
    pos = _campioni(size, perc_verifica, seme)
    _stampa("PASSO campione-prima %d" % len(pos))
    prima = {}
    fd = os.open(path, os.O_RDONLY)
    try:
        for p in pos:
            prima[p] = hashlib.sha256(_leggi(fd, p)).hexdigest()
    finally:
        os.close(fd)

    _stampa("PASSO cancellazione")
    if metodo == "sovrascrittura":
        _sovrascrivi(path, size)
    elif metodo in ("ata", "ata-enhanced"):
        _ata(path, metodo == "ata-enhanced")
    elif metodo == "nvme":
        _nvme(path)
    else:
        raise RuntimeError("metodo-sconosciuto")
    _svuota_cache()

    _stampa("PASSO verifica %d" % len(pos))
    zeri_ok, cambiati, letti = 0, 0, 0
    zero = bytes(CAMPIONE)
    fd = os.open(path, os.O_RDONLY)
    try:
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        except OSError:
            pass
        for i, p in enumerate(pos):
            b = _leggi(fd, p)
            letti += 1
            if b == zero[:len(b)]:
                zeri_ok += 1
            if hashlib.sha256(b).hexdigest() != prima[p] or b == zero[:len(b)]:
                cambiati += 1
            if i % 50 == 0:
                _stampa("VERIFICA %d" % int((i + 1) * 100 / len(pos)))
    finally:
        os.close(fd)
    if metodo == "sovrascrittura":
        ok = zeri_ok == letti
        regola = "tutti i campioni a zero"
    else:
        # dopo Secure Erase / Format i dati tornano zeri o valori casuali (cifrati):
        # basta che NESSUN campione sia rimasto come prima
        ok = cambiati == letti
        regola = "nessun campione uguale a prima"
    esito.update(fine=_dt.datetime.now().isoformat(timespec="seconds"), ok=ok,
                 verifica={"percentuale": perc_verifica, "campioni": letti, "a_zero": zeri_ok,
                           "cambiati": cambiati, "regola": regola, "seme": seme})
    if metodo.startswith("ata"):
        esito["password_ata_temporanea"] = PASSWORD_ATA
    _stampa("ESITO " + json.dumps(esito, ensure_ascii=False))
    return esito


# ------------------------------------------------------------------ attestato
def cartella_attestati():
    from pathlib import Path
    try:
        from nxs_pratiche import corrente
        base = Path(corrente.loot())
    except Exception:                                   # noqa: BLE001
        base = Path.home() / "NexusSec-loot"
    c = base / "attestati-cancellazione"
    c.mkdir(parents=True, exist_ok=True)
    return c


def _chiave_postazione():
    """Chiave Ed25519 della postazione (creata al primo attestato) per firmare.
    Ritorna (privata, pubblica_pem) o (None, '') se openssl non c'e'."""
    from pathlib import Path
    if not shutil.which("openssl"):
        return None, ""
    d = Path(os.environ.get("NXS_CONF_DIR", Path.home() / ".config" / "nxs")) / "attestati"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    priv, pub = d / "chiave.pem", d / "chiave.pub.pem"
    if not priv.exists():
        r = subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", str(priv)],
                           capture_output=True)
        if r.returncode != 0:
            return None, ""
        os.chmod(priv, 0o600)
        subprocess.run(["openssl", "pkey", "-in", str(priv), "-pubout", "-out", str(pub)],
                       capture_output=True)
    try:
        return priv, pub.read_text()
    except OSError:
        return None, ""


def _firma(dati: bytes):
    priv, pub = _chiave_postazione()
    if not priv:
        return "", ""
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(dati)
        nome = f.name
    try:
        r = subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", str(priv), "-rawin", "-in", nome],
                           capture_output=True)
        if r.returncode != 0:
            return "", pub
        import base64
        return base64.b64encode(r.stdout).decode(), pub
    finally:
        os.unlink(nome)


def attestato(esito, operatore, riferimento, testi=None):
    """Scrive JSON + HTML dell'attestato; ritorna (percorso_html, sha256_json)."""
    T = testi or (lambda k, **kw: k)
    c = cartella_attestati()
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = c / ("attestato-%s-%s" % (stamp, re.sub(r"[^A-Za-z0-9]+", "", esito.get("seriale", ""))[:24] or "disco"))
    try:
        ver = open("/etc/nexussec-release").read().strip()
    except OSError:
        ver = ""
    dati = dict(esito, operatore=operatore, riferimento=riferimento, sistema="NexusSec OS " + ver,
                norma="NIST SP 800-88 rev. 1")
    corpo = json.dumps(dati, ensure_ascii=False, indent=2, sort_keys=True).encode()
    impronta = hashlib.sha256(corpo).hexdigest()
    firma, pub = _firma(corpo)
    with open(str(base) + ".json", "wb") as f:
        f.write(corpo)
    if firma:
        with open(str(base) + ".json.sig", "w") as f:
            f.write(firma + "\n")
    import html as H
    from nxs_disks.model import human
    v = dati.get("verifica", {})
    righe = [
        (T("dk.wipe.a.disk"), "%s · %s" % (dati.get("modello", ""), human(dati.get("byte", 0)))),
        (T("dk.wipe.a.serial"), dati.get("seriale", "")),
        (T("dk.wipe.a.method"), T("dk.wipe.m." + dati.get("metodo", ""))),
        (T("dk.wipe.a.level"), "%s (%s)" % (dati.get("livello", ""), dati["norma"])),
        (T("dk.wipe.a.when"), "%s → %s" % (dati.get("inizio", ""), dati.get("fine", ""))),
        (T("dk.wipe.a.check"), T("dk.wipe.a.check_v", n=v.get("campioni", 0), p="%g" % v.get("percentuale", 0),
                                 z=v.get("a_zero", 0), c=v.get("cambiati", 0))),
        (T("dk.wipe.a.result"), T("dk.wipe.a.ok") if dati.get("ok") else T("dk.wipe.a.ko")),
        (T("dk.wipe.a.operator"), operatore), (T("dk.wipe.a.ref"), riferimento),
        (T("dk.wipe.a.system"), dati["sistema"]),
    ]
    if dati.get("hpa") == "si":
        righe.append((T("dk.wipe.a.hpa"), T("dk.wipe.a.hpa_si")))
    if dati.get("tipo") in ("ssd", "nvme", "usb", "sd") and dati.get("metodo") == "sovrascrittura":
        righe.append((T("dk.wipe.a.note"), T("dk.wipe.a.ssd_clear")))
    if dati.get("password_ata_temporanea"):
        righe.append((T("dk.wipe.a.note"), T("dk.wipe.a.ata_pw", p=dati["password_ata_temporanea"])))
    esito_txt = T("dk.wipe.a.ok") if dati.get("ok") else T("dk.wipe.a.ko")
    tab = "".join("<tr><th>%s</th><td%s>%s</td></tr>" % (
        H.escape(a), (' class="ok"' if dati.get("ok") else ' class="ko"') if b == esito_txt else "",
        H.escape(str(b))) for a, b in righe)
    doc = """<!DOCTYPE html><html lang="it"><head><meta charset="utf-8"><title>%s</title>
<style>body{font:14px "DejaVu Sans",sans-serif;max-width:820px;margin:30px auto;color:#111}
h1{font-size:20px;border-bottom:2px solid #0b3d91;padding-bottom:6px}table{border-collapse:collapse;width:100%%}
th{text-align:left;width:200px;color:#444;vertical-align:top}th,td{padding:7px 8px;border-bottom:1px solid #ddd}
.ok{color:#0a7d32;font-weight:bold}.ko{color:#b00020;font-weight:bold}code,pre{font-size:11px;word-break:break-all;white-space:pre-wrap}
.firme{margin-top:50px;display:flex;gap:60px}.firme div{flex:1;border-top:1px solid #333;padding-top:6px;color:#444}</style></head>
<body><h1>%s</h1><p>%s</p><table>%s</table>
<h3>%s</h3><p><code>SHA-256 %s</code></p>%s
<div class="firme"><div>%s</div><div>%s</div></div></body></html>""" % (
        H.escape(T("dk.wipe.a.title")), H.escape(T("dk.wipe.a.title")), H.escape(T("dk.wipe.a.intro")), tab,
        H.escape(T("dk.wipe.a.integrity")), impronta,
        ("<p>%s</p><pre>%s</pre><p>%s</p><pre>%s</pre>" % (
            H.escape(T("dk.wipe.a.sig")), H.escape(firma), H.escape(T("dk.wipe.a.pub")), H.escape(pub)))
        if firma else "",
        H.escape(T("dk.wipe.a.sign_op")), H.escape(T("dk.wipe.a.sign_wit")))
    with open(str(base) + ".html", "w", encoding="utf-8") as f:
        f.write(doc)
    try:
        from nxs_profiles import registro
        registro.annota("cancellazione-certificata", disco=dati.get("disco"), seriale=dati.get("seriale"),
                        metodo=dati.get("metodo"), livello=dati.get("livello"), esito=dati.get("ok"),
                        attestato=str(base) + ".json", sha256=impronta)
    except Exception:                                   # noqa: BLE001
        pass
    return str(base) + ".html", impronta


def attestati():
    """Attestati gia' fatti (piu' recenti prima)."""
    c = cartella_attestati()
    return sorted(c.glob("attestato-*.html"), reverse=True)
