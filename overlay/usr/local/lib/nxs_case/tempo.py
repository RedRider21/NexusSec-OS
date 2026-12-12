# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Linea temporale del caso - logica pura, senza GTK.

Mette su UNA sola cronologia (orari UTC) tutto cio' che il caso contiene:

- i file delle immagini acquisite (corpo di fls: creato, modificato, letto,
  metadati cambiati), e gli storici dei browser estratti dalle immagini;
- le raccolte del primo intervento: avvio dei processi, registri eventi di
  Windows (accessi, utenti, servizi, attivita' pianificate...), registri di
  Linux, connessioni, avvio automatico, storici dei browser.

L'archivio e' analisi/linea-temporale.sqlite: si ricostruisce quando arrivano
dati nuovi (gli eventi segnati dall'analista vengono conservati) e si filtra
per periodo, tipo e parola senza caricare tutto in memoria. Gli eventi
segnati finiscono nella relazione; segnare e togliere il segno resta nella
catena di custodia.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sqlite3
import subprocess
import time

from nxs_case import model, primo

TIPI = ("File", "Registri", "Accessi", "Processi", "Rete", "Avvio", "Browser")
NOME_DB = "linea-temporale.sqlite"
LOGON = {"2": "interattivo", "3": "dalla rete", "4": "batch", "5": "servizio", "7": "sblocco",
         "8": "rete in chiaro", "9": "nuove credenziali", "10": "desktop remoto", "11": "credenziali in cache"}
MACB = (("b", "creato"), ("m", "modificato"), ("c", "metadati cambiati"), ("a", "letto"))
BROWSER_IMG = re.compile(r"(chrome|chromium|edge|brave|mozilla|firefox)[^|]*/(History|places\.sqlite)(-wal)?$", re.I)


def percorso_db(caso):
    return os.path.join(caso.dir, "analisi", NOME_DB)


def _apri(p):
    con = sqlite3.connect(p)
    con.execute("CREATE TABLE IF NOT EXISTS eventi(id INTEGER PRIMARY KEY, quando TEXT, tipo TEXT, "
                "evento TEXT, fonte TEXT, dettaglio TEXT, segnato INTEGER DEFAULT 0)")
    return con


# --- testi degli eventi di Windows ------------------------------------------
def testo_evento(eid, d, registro=""):
    """(tipo, testo) leggibile per un evento di Windows."""
    u = d.get("TargetUserName") or "?"
    lt = LOGON.get(d.get("LogonType", ""), d.get("LogonType", ""))
    ip = d.get("IpAddress", "")
    da = " da %s" % ip if ip and ip not in ("-", "::1", "127.0.0.1") else ""
    T = {
        4624: ("Accessi", "Accesso riuscito di %s (%s)%s" % (u, lt, da)),
        4625: ("Accessi", "Accesso fallito per %s (%s)%s" % (u, lt, da)),
        4648: ("Accessi", "Accesso con credenziali esplicite di %s verso %s" % (d.get("SubjectUserName", "?"), u)),
        4672: ("Accessi", "Privilegi speciali assegnati a %s" % d.get("SubjectUserName", "?")),
        4720: ("Accessi", "Creato l'utente %s" % u),
        4722: ("Accessi", "Attivato l'utente %s" % u),
        4724: ("Accessi", "Reimpostata la password di %s" % u),
        4728: ("Accessi", "Aggiunto %s al gruppo globale %s" % (d.get("MemberName") or d.get("MemberSid", "?"), u)),
        4732: ("Accessi", "Aggiunto %s al gruppo %s" % (d.get("MemberName") or d.get("MemberSid", "?"), u)),
        4738: ("Accessi", "Modificato l'utente %s" % u),
        4698: ("Avvio", "Creata l'attivita' pianificata %s" % d.get("TaskName", "?")),
        4702: ("Avvio", "Modificata l'attivita' pianificata %s" % d.get("TaskName", "?")),
        1102: ("Registri", "Cancellato il registro di sicurezza"),
        104: ("Registri", "Cancellato un registro eventi"),
        7045: ("Avvio", "Installato il servizio %s (%s)" % (d.get("ServiceName", "?"), d.get("ImagePath", ""))),
        6005: ("Registri", "Avvio del servizio registro eventi (accensione)"),
        6006: ("Registri", "Arresto del servizio registro eventi (spegnimento)"),
        4104: ("Processi", "Eseguito uno script PowerShell"),
        1116: ("Registri", "Defender: rilevata %s" % d.get("ThreatName", "una minaccia")),
        1117: ("Registri", "Defender: intervento su %s" % d.get("ThreatName", "una minaccia")),
        5001: ("Registri", "Defender: protezione in tempo reale disattivata"),
    }
    if registro.endswith("Sysmon/Operational"):
        S = {1: ("Processi", "Avviato %s" % os.path.basename(d.get("Image", "?"))),
             3: ("Rete", "Connessione verso %s:%s (%s)" % (d.get("DestinationIp", "?"), d.get("DestinationPort", ""),
                                                          os.path.basename(d.get("Image", "")))),
             11: ("File", "Creato %s" % d.get("TargetFilename", "?")),
             22: ("Rete", "Richiesta DNS di %s" % d.get("QueryName", "?"))}
        if eid in S:
            return S[eid]
    return T.get(eid, ("Registri", "Evento %s (%s)" % (eid, registro)))


# --- sorgenti --------------------------------------------------------------
def _da_corpo(p, fonte):
    """Eventi dei file dal corpo di fls (formato body di TSK)."""
    with open(p, encoding="utf-8", errors="replace") as f:
        for riga in f:
            if "|" not in riga:
                continue
            try:
                _, resto = riga.rstrip("\n").split("|", 1)
                parti = resto.rsplit("|", 9)
                nome = parti[0]
                tempi = dict(zip("macb", (int(x or 0) for x in parti[6:10])))
                dim = parti[5]
            except (ValueError, IndexError):
                continue
            perora = {}
            for k, v in tempi.items():
                if v > 0:
                    perora.setdefault(v, set()).add(k)
            for t, lett in perora.items():
                parole = [w for k, w in MACB if k in lett]
                testo = " e ".join(parole)
                yield (time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t)), "File",
                       "%s %s" % (testo[:1].upper() + testo[1:], nome), fonte,
                       "%s byte, %s" % (dim, "".join(k for k in "macb" if k in lett)))


def _da_browser(p, fonte):
    for tipo, q, url, extra in primo.browser(p):
        if tipo == "download":
            nome = re.split(r"[\\/]", extra or "")[-1] or "file"
            yield (q, "Browser", "Scaricato %s da %s" % (nome, primo._host_url(url) or "?"), fonte,
                   "%s -> %s" % (url, extra))
        else:
            yield (q, "Browser", "Visitato %s" % url[:300], fonte, extra or "")


def _da_raccolta(c, info):
    pc = info.get("computer") or "?"
    nomi_sid = {r.get("sid", ""): r.get("nome", "") for r in (primo.leggi(c, "utenti") or []) if r.get("sid")}
    for r in primo.leggi(c, "processi") or []:
        q = primo.utc(r.get("avvio"))
        nome = r.get("nome") or os.path.basename(r.get("percorso") or "") or (r.get("comando") or "").split(" ")[0]
        if q and nome:
            yield (q, "Processi", "Avviato %s (pid %s, genitore %s)" % (nome, r.get("pid"), r.get("ppid")),
                   "%s processi" % pc, r.get("comando") or r.get("percorso") or "")
    for r in primo.leggi(c, "eventi") or []:
        q = primo.utc(r.get("quando"))
        try:
            eid = int(r.get("id") or 0)
        except ValueError:
            continue
        if q:
            d = primo.dati_evento(r.get("dati"))
            if not d.get("MemberName") and d.get("MemberSid") in nomi_sid:
                d["MemberName"] = nomi_sid[d["MemberSid"]]
            tipo, testo = testo_evento(eid, d, r.get("registro", ""))
            yield (q, tipo, testo, "%s %s %d" % (pc, (r.get("registro") or "").split("/")[0].replace("Microsoft-Windows-", ""), eid),
                   r.get("dati") or "")
    for r in primo.leggi(c, "connessioni") or []:
        q = primo.utc(r.get("inizio"))
        if q and r.get("remoto") and r.get("remoto") not in ("0.0.0.0", "::"):
            yield (q, "Rete", "Connessione verso %s:%s (%s)" % (r.get("remoto"), r.get("porta_remota"), r.get("processo")),
                   "%s connessioni" % pc, r.get("stato") or "")
    for r in primo.leggi(c, "attivita") or []:
        for campo, verbo in (("creata", "Creata"), ("ultima", "Eseguita")):
            q = primo.utc(r.get(campo))
            if q:
                yield (q, "Avvio", "%s l'attivita' pianificata %s%s" % (verbo, r.get("cartella", ""), r.get("nome")),
                       "%s attivita'" % pc, r.get("comando") or "")
    for r in primo.leggi(c, "avvio") or []:
        q = primo.utc(r.get("data"))
        if q:
            yield (q, "Avvio", "Avvio automatico: %s" % (r.get("nome") or r.get("comando", "")[:80]),
                   "%s %s" % (pc, r.get("dove", "")[:40]), r.get("comando") or "")
    for r in primo.leggi(c, "utenti") or []:
        for campo, testo in (("ultimo_accesso", "Ultimo accesso di %s"), ("password_cambiata", "Password cambiata di %s")):
            q = primo.utc(r.get(campo))
            if q:
                yield (q, "Accessi", testo % r.get("nome"), "%s utenti" % pc, "")
    for f in ("registri.txt", "auth.log.txt", "secure.txt", "messages.txt"):
        p = os.path.join(c, f)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            for riga in fh:
                parti = riga.rstrip("\n").split(" ", 2)
                q = primo.utc(parti[0]) if parti else ""
                if not q or len(parti) < 3:
                    continue
                msg = parti[2]
                prog = msg.split(":", 1)[0]
                tipo = "Accessi" if re.match(r"(sshd|sudo|su|login|useradd|usermod|passwd|systemd-logind|gdm|lightdm)\b",
                                             prog) else "Registri"
                yield (q, tipo, msg[:300], "%s %s" % (pc, f.replace(".txt", "")), "")
    p = os.path.join(c, "accessi.txt")
    if os.path.isfile(p):
        with open(p, encoding="utf-8", errors="replace") as fh:
            for riga in fh:
                m = re.match(r"^(\S+)\s+(\S+(?: boot)?)\s+(\S*)\s+(\d{4}-\d\d-\d\dT\S+)", riga)
                if m:
                    q = primo.utc(m.group(4))
                    if q:
                        testo = ("Accensione del sistema" if m.group(1) == "reboot"
                                 else "Accesso di %s (%s) da %s" % (m.group(1), m.group(2), m.group(3) or "locale"))
                        yield (q, "Accessi", testo, "%s last" % pc, riga.strip()[:200])
    bdir = os.path.join(c, "browser")
    if os.path.isdir(bdir):
        for f in sorted(os.listdir(bdir)):
            if not f.endswith("-wal"):
                yield from _da_browser(os.path.join(bdir, f), "%s %s" % (pc, primo._nome_browser(f)))


# --- estrazione dei browser dalle immagini ------------------------------------
def estrai_browser(caso, avanza=None):
    """Estrae con icat gli storici dei browser trovati nel corpo di fls."""
    ana = os.path.join(caso.dir, "analisi")
    out = os.path.join(ana, "estratti")
    if not model.have("icat") or not os.path.isdir(ana):
        return []
    fatti = []
    for f in sorted(os.listdir(ana)):
        if not f.endswith("-corpo.body"):
            continue
        base = f[:-len("-corpo.body")]
        img = os.path.join(caso.dir, "immagini", base + ".E01")
        if not os.path.isfile(img):
            cand = [x for x in os.listdir(os.path.join(caso.dir, "immagini"))
                    if x.startswith(base + ".")] if os.path.isdir(os.path.join(caso.dir, "immagini")) else []
            img = os.path.join(caso.dir, "immagini", cand[0]) if cand else ""
        if not img:
            continue
        try:
            with open(os.path.join(ana, base + "-partizioni.json"), encoding="utf-8") as fh:
                parti = json.load(fh)
        except (OSError, ValueError):
            parti = {"": 0}
        candidati = []
        with open(os.path.join(ana, f), encoding="utf-8", errors="replace") as fh:
            for riga in fh:
                if BROWSER_IMG.search(riga.rstrip("\n").rsplit("|", 9)[0]) and "($FILE_NAME)" not in riga:
                    candidati.append(riga)
        if not candidati:
            continue
        try:
            with model.immagine_raw(caso, img, avanza) as raw:
                fatti += _estrai(caso, candidati, raw, img, base, parti, out, avanza, len(fatti))
        except RuntimeError as e:
            caso.registra("ESTRAZIONE NON ESEGUITA", str(e))
    return fatti


def _estrai(caso, candidati, raw, img, base, parti, out, avanza, gia):
    fatti = []
    for riga in candidati:
        try:
            _, resto = riga.split("|", 1)
            v = resto.rsplit("|", 9)
            nome, inode, dim = v[0], v[1], int(v[5] or 0)
        except (ValueError, IndexError):
            continue
        if dim <= 0 or gia + len(fatti) >= 60:
            continue
        m = re.match(r"^/(p\d+)/", nome)
        pref = m.group(1) if m else ""
        off = parti.get(pref, 0)
        os.makedirs(out, exist_ok=True)
        dest = os.path.join(out, "%s_%s" % (base, re.sub(r"[^A-Za-z0-9._-]+", "_", nome.strip("/"))[-150:]))
        if avanza:
            avanza("Estrazione di %s..." % nome[-60:])
        argv = ["icat"] + (["-o", str(off)] if off else []) + [raw, inode]
        try:
            with open(dest, "wb") as o:
                r = subprocess.run(argv, stdout=o, stderr=subprocess.PIPE, timeout=600)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and os.path.getsize(dest) > 0:
            caso.registra("ESTRATTO DALL'IMMAGINE", "file=%s inode=%s immagine=%s strumento=%s sha256=%s"
                          % (nome, inode, os.path.basename(img), model.versione("icat"), model.sha256(dest)))
            fatti.append((dest, nome))
        else:
            os.remove(dest)
    return fatti


# --- costruzione ---------------------------------------------------------------
def costruisci(caso, avanza=None):
    ana = os.path.join(caso.dir, "analisi")
    os.makedirs(ana, exist_ok=True)
    p = percorso_db(caso)
    segnati = set()
    if os.path.isfile(p):
        con = _apri(p)
        segnati = {tuple(r) for r in con.execute("SELECT quando, tipo, evento, fonte FROM eventi WHERE segnato=1")}
        con.close()
    nuovo = p + ".nuovo"
    if os.path.exists(nuovo):
        os.remove(nuovo)
    con = _apri(nuovo)
    conta, fonti = {}, {}
    lotto = []

    def metti(ev):
        lotto.append(ev)
        conta[ev[1]] = conta.get(ev[1], 0) + 1
        if len(lotto) >= 20000:
            scarica()

    def scarica():
        con.executemany("INSERT INTO eventi(quando, tipo, evento, fonte, dettaglio) VALUES(?,?,?,?,?)", lotto)
        del lotto[:]

    for f in sorted(os.listdir(ana)):
        if f.endswith("-corpo.body"):
            if avanza:
                avanza("File dell'immagine %s..." % f[:-11])
            n0 = sum(conta.values())
            for ev in _da_corpo(os.path.join(ana, f), "%s (fls)" % f[:-11]):
                metti(ev)
            fonti[f] = sum(conta.values()) - n0
    for dest, nome in estrai_browser(caso, avanza):
        n0 = sum(conta.values())
        m = BROWSER_IMG.search(nome)
        for ev in _da_browser(dest, "%s (immagine)" % (m.group(1).capitalize() if m else "browser")):
            metti(ev)
        fonti[os.path.basename(dest)] = sum(conta.values()) - n0
    for info in primo.importate(caso):
        if avanza:
            avanza("Raccolta %s..." % info["nome"])
        n0 = sum(conta.values())
        for ev in _da_raccolta(info["cartella"], info):
            metti(ev)
        fonti[info["nome"]] = sum(conta.values()) - n0
    scarica()
    con.execute("CREATE INDEX IF NOT EXISTS i_quando ON eventi(quando)")
    rimessi = 0
    for s in segnati:
        rimessi += con.execute("UPDATE eventi SET segnato=1 WHERE quando=? AND tipo=? AND evento=? AND fonte=?", s).rowcount
    con.commit()
    con.close()
    os.replace(nuovo, p)
    tot = sum(conta.values())
    caso.registra("LINEA TEMPORALE COSTRUITA", "eventi=%d %s fonti=%s segnati_conservati=%d"
                  % (tot, " ".join("%s=%d" % (k, v) for k, v in sorted(conta.items())),
                     ",".join("%s:%d" % kv for kv in fonti.items()) or "-", rimessi))
    if not tot:
        return (True, "nessun evento: acquisisci e analizza un'immagine o importa una raccolta del primo intervento")
    return (True, "%d eventi da %d fonti" % (tot, len(fonti)))


# --- consultazione -------------------------------------------------------------
def stato(caso):
    p = percorso_db(caso)
    if not os.path.isfile(p):
        return None
    con = _apri(p)
    try:
        tot, seg = con.execute("SELECT COUNT(*), COALESCE(SUM(segnato),0) FROM eventi").fetchone()
        return {"totale": tot, "segnati": seg}
    finally:
        con.close()


def filtra(caso, da="", a="", tipo="", solo_segnati=False, parola="", limite=5000):
    """(righe, totale_filtrato). Righe: (id, quando, tipo, evento, fonte, dettaglio, segnato)."""
    p = percorso_db(caso)
    if not os.path.isfile(p):
        return [], 0
    w, par = [], []
    if da:
        w.append("quando >= ?"); par.append(da)
    if a:
        w.append("quando <= ?"); par.append(a)
    if tipo:
        w.append("tipo = ?"); par.append(tipo)
    if solo_segnati:
        w.append("segnato = 1")
    for x in (parola or "").split():
        w.append("(evento LIKE ? OR dettaglio LIKE ? OR fonte LIKE ?)")
        par += ["%" + x + "%"] * 3
    dove = (" WHERE " + " AND ".join(w)) if w else ""
    con = _apri(p)
    try:
        tot = con.execute("SELECT COUNT(*) FROM eventi" + dove, par).fetchone()[0]
        righe = con.execute("SELECT id, quando, tipo, evento, fonte, dettaglio, segnato FROM eventi" + dove +
                            " ORDER BY quando, id LIMIT ?", par + [limite]).fetchall()
    finally:
        con.close()
    return righe, tot


def segna(caso, eid, valore=True):
    con = _apri(percorso_db(caso))
    try:
        r = con.execute("SELECT quando, evento, fonte FROM eventi WHERE id=?", (eid,)).fetchone()
        con.execute("UPDATE eventi SET segnato=? WHERE id=?", (1 if valore else 0, eid))
        con.commit()
    finally:
        con.close()
    if r:
        caso.registra("EVENTO SEGNATO" if valore else "SEGNO TOLTO", "%s %s (%s)" % (r[0], r[1][:200], r[2]))


def segnati(caso):
    return filtra(caso, solo_segnati=True, limite=2000)[0]


def esporta_csv(caso, righe):
    ana = os.path.join(caso.dir, "analisi")
    dest = os.path.join(ana, "linea-temporale-%s.csv" % time.strftime("%Y%m%d-%H%M%S", time.gmtime()))
    with open(dest, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quando_utc", "tipo", "evento", "fonte", "dettaglio", "segnato"])
        for r in righe:
            w.writerow([r[1], r[2], r[3], r[4], r[5], "si" if r[6] else ""])
    caso.registra("LINEA TEMPORALE ESPORTATA", "file=%s righe=%d sha256=%s"
                  % (os.path.basename(dest), len(righe), model.sha256(dest)))
    return dest
