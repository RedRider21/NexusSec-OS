# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Verifica dei rilevamenti del Purple team, in tre modi.

  a) rete     Suricata di NexusSec in ascolto durante l'attacco; si leggono
              gli allarmi (eve.json) nella fascia oraria di ogni prova.
  b) registri i registri eventi del bersaglio (.evtx) o i log, passati a
              Hayabusa/Chainsaw con le regole Sigma.
  c) manuale  l'operatore segna rilevato/parziale/non rilevato (es. dal SOC
              del cliente), con nota e orario.

L'esito di ogni tecnica finisce in stato()['verifiche'][id] =
  {esito: 'ok'|'parziale'|'no', dopo_s, come, nota, regola}.
Niente eccezioni verso la GUI.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

from . import model as M


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _combacia(testo, riferimenti):
    """Vero se il testo dell'allarme ricorda una delle regole attese.
    Confronto morbido: basta che le parole forti del riferimento ci siano."""
    t = _norm(testo)
    for r in riferimenti:
        parole = [w for w in _norm(r).split() if len(w) > 3]
        if parole and sum(1 for w in parole if w in t) >= max(1, len(parole) // 2):
            return True
    return False


# ---- c) manuale ---------------------------------------------------------
def segna_manuale(tid, esito, nota="", dopo_s=None, regola=""):
    """esito = 'ok' | 'parziale' | 'no'. Scrive la verifica a mano."""
    if esito not in ("ok", "parziale", "no"):
        return False
    s = M.stato()
    s["verifiche"][tid] = {"esito": esito, "come": "manuale", "nota": nota,
                           "dopo_s": dopo_s, "regola": regola}
    M.salva_stato(s)
    return True


# ---- a) rete: Suricata --------------------------------------------------
def eve_path():
    return M.cartella() / "suricata" / "eve.json"


def suricata_attiva():
    p = M.cartella() / "suricata" / "suricata.pid"
    try:
        pid = int(p.read_text().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def avvia_suricata(interfaccia=None, log=print):
    """Avvia Suricata in ascolto, eve.json nell'esercizio. Serve root (doas):
    sniffing = privilegi reali. Ritorna True se e' partita (o gia' attiva)."""
    if suricata_attiva():
        return True
    d = M.cartella() / "suricata"
    d.mkdir(parents=True, exist_ok=True)
    if not interfaccia:
        interfaccia = _interfaccia_default()
    if not interfaccia:
        log("[!] nessuna interfaccia di rete trovata.")
        return False
    try:
        from nxs_profiles import isolation
        if not isolation.is_installed("suricata"):
            log("[*] installo suricata (prima volta)...\n")
            isolation.install("suricata", log=log)
    except Exception:                                   # noqa: BLE001
        pass
    cmd = ["doas", "suricata", "-i", interfaccia, "--set",
           "outputs.1.eve-log.filename=%s" % str(d / "eve.json"),
           "-l", str(d), "-D"]
    try:
        subprocess.run(cmd, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError) as ex:
        log("[!] Suricata non avviata: %s\n" % ex)
        return False
    time.sleep(1)
    return eve_path().parent.exists()


def ferma_suricata(log=print):
    pid = suricata_attiva()
    if not pid:
        return
    try:
        subprocess.run(["doas", "kill", str(pid)], check=False, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass


def _interfaccia_default():
    try:
        out = subprocess.run(["ip", "-o", "route", "get", "1.1.1.1"],
                             capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"\bdev\s+(\S+)", out)
        return m.group(1) if m else None
    except (OSError, subprocess.SubprocessError):
        return None


def _allarmi(dal_epoch, al_epoch):
    """Allarmi Suricata (signature, timestamp) nella finestra [dal, al]."""
    fuori = []
    p = eve_path()
    try:
        righe = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return fuori
    for r in righe[-50000:]:
        try:
            ev = json.loads(r)
        except ValueError:
            continue
        if ev.get("event_type") != "alert":
            continue
        ts = _ts(ev.get("timestamp", ""))
        if ts is None or ts < dal_epoch - 2 or ts > al_epoch + 90:
            continue
        fuori.append((ev.get("alert", {}).get("signature", ""), ts))
    return fuori


def _ts(s):
    # 2026-12-15T10:05:02.123456+0100
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)", s or "")
    if not m:
        return None
    try:
        import calendar
        tt = tuple(int(x) for x in m.groups()) + (0, 0, -1)
        return calendar.timegm(time.struct_time(tt)) - _offset(s)
    except Exception:                                   # noqa: BLE001
        return None


def _offset(s):
    m = re.search(r"([+-])(\d\d):?(\d\d)$", s or "")
    if not m:
        return 0
    seg = (int(m.group(2)) * 3600 + int(m.group(3)) * 60)
    return seg if m.group(1) == "+" else -seg


def _epoch_prova(tid, campo):
    """inizio/fine di una prova (stringa HH:MM:SS) in epoch di oggi."""
    s = M.stato()["prove"].get(tid, {}).get(campo)
    if not s:
        return None
    try:
        h, mi, se = (int(x) for x in s.split(":"))
        og = time.localtime()
        tt = (og.tm_year, og.tm_mon, og.tm_mday, h, mi, se, 0, 0, -1)
        return time.mktime(tt)
    except (ValueError, OverflowError):
        return None


def verifica_rete(ids=None, log=print):
    """Per ogni tecnica scelta con piano rete/entrambi: cerca negli allarmi
    Suricata della sua fascia oraria una firma che la ricordi."""
    c = M.config()
    ids = ids or c.get("scelte", [])
    s = M.stato()
    n = 0
    for tid in ids:
        t = M.tecnica(tid)
        if not t or t["piano"] not in ("rete", "entrambi"):
            continue
        dal = _epoch_prova(tid, "inizio")
        al = _epoch_prova(tid, "fine") or (dal + 120 if dal else None)
        if dal is None:
            continue
        all = _allarmi(dal, al)
        trovato = next(((sig, ts) for sig, ts in all if _combacia(sig, t["suricata"])), None)
        if trovato:
            sig, ts = trovato
            s["verifiche"][tid] = {"esito": "ok", "come": "rete",
                                   "dopo_s": max(0, round(ts - dal)), "regola": sig, "nota": ""}
        elif all:
            s["verifiche"][tid] = {"esito": "parziale", "come": "rete", "dopo_s": None,
                                   "regola": all[0][0], "nota": "allarme presente ma di altro tipo"}
        else:
            s["verifiche"][tid] = {"esito": "no", "come": "rete", "dopo_s": None,
                                   "regola": "", "nota": ""}
        n += 1
    M.salva_stato(s)
    log("[*] verifica di rete: %d tecniche.\n" % n)
    return n


# ---- b) registri: Hayabusa / Chainsaw -----------------------------------
def verifica_registri(percorso, ids=None, log=print):
    """Passa i registri eventi del bersaglio a Hayabusa e cerca, fra i
    rilevamenti, le regole Sigma attese da ogni tecnica. 'percorso' = cartella
    con i .evtx (o un singolo file)."""
    c = M.config()
    ids = ids or c.get("scelte", [])
    testo = _hayabusa(percorso, log)
    if testo is None:
        return 0
    s = M.stato()
    n = 0
    for tid in ids:
        t = M.tecnica(tid)
        if not t or t["piano"] not in ("registri", "entrambi") or not t["sigma"]:
            continue
        reg = next((r for r in t["sigma"] if _combacia(testo, [r])), None)
        if reg:
            s["verifiche"][tid] = {"esito": "ok", "come": "registri", "dopo_s": None,
                                   "regola": reg, "nota": ""}
        else:
            # prova piu' larga: compare qualsiasi parola forte della regola
            if _combacia(testo, t["sigma"]):
                s["verifiche"][tid] = {"esito": "parziale", "come": "registri",
                                       "dopo_s": None, "regola": "", "nota": "evento presente, regola non piena"}
            else:
                s["verifiche"][tid] = {"esito": "no", "come": "registri",
                                       "dopo_s": None, "regola": "", "nota": ""}
        n += 1
    M.salva_stato(s)
    log("[*] verifica dai registri: %d tecniche.\n" % n)
    return n


def _hayabusa(percorso, log=print):
    try:
        from nxs_profiles import isolation
        if not isolation.is_installed("hayabusa"):
            log("[*] installo hayabusa (prima volta)...\n")
            isolation.install("hayabusa", log=log)
        out = M.cartella() / "hayabusa.csv"
        argv = ["csv-timeline", "-d", str(percorso), "-o", str(out),
                "-w", "-q", "--no-wizard"]
        riga = isolation.build_cmd("hayabusa", argv, interactive=False, log=log)
        if not riga:
            return None
        subprocess.run(riga, check=False, timeout=1800)
        return out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
    except Exception as ex:                             # noqa: BLE001
        log("[!] Hayabusa: %s\n" % ex)
        return None
