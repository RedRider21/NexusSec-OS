# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Presidio NIS2 - dati dell'ente, archivio, storico. Niente GTK qui.

Ogni ente ha la sua cartella in ~/NexusSec-loot/presidio/<sigla>/ (sta nella
persistenza, come i casi forensi):

  ente.json          dati dell'ente, reti e domini, autorizzazione
  controlli.json     ultimo giro dei controlli di base (rete + autovalutazione)
  autovalutazione.json  risposte alle domande sulle misure
  storico.jsonl      una riga per ogni giro dei controlli (sintesi)
  perimetro.json     ultimo stato del perimetro esposto + novita'
  incidenti/INC-AAAA-NNN.json
  violazioni.jsonl   registro delle violazioni di dati personali (GDPR art. 33.5),
                     append-only concatenato da sha256 come il registro incarichi
  rapporti/          rapporti HTML e bozze delle notifiche

L'ente in uso e' scritto in ~/.config/nxs/presidio-ente (solo la sigla).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(os.environ.get("NXS_PRESIDIO_DIR")
            or os.path.expanduser("~/NexusSec-loot/presidio"))
CONF = Path(os.environ.get("NXS_CONF_DIR") or os.path.expanduser("~/.config/nxs"))
SCELTO = CONF / "presidio-ente"

TIPI = ("importante", "essenziale")


def adesso():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or adesso()).strftime("%Y-%m-%dT%H:%M:%SZ")


def da_iso(s):
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def locale(s_iso, con_ora=True):
    """Orario UTC salvato -> ora locale leggibile (gg/mm/aaaa hh:mm)."""
    dt = da_iso(s_iso) if isinstance(s_iso, str) else s_iso
    if not dt:
        return "—"
    dt = dt.astimezone()
    return dt.strftime("%d/%m/%Y %H:%M" if con_ora else "%d/%m/%Y")


def sigla(nome):
    s = re.sub(r"[^a-z0-9]+", "-", (nome or "").lower()).strip("-")
    return s[:48] or "ente"


def _scrivi(p: Path, dati):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _leggi(p: Path, vuoto=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return vuoto


# ---------------------------------------------------------------- enti
def elenco_enti():
    out = []
    if BASE.is_dir():
        for d in sorted(BASE.iterdir()):
            e = _leggi(d / "ente.json")
            if isinstance(e, dict):
                out.append(e)
    return out


def ente_corrente():
    try:
        s = SCELTO.read_text().strip()
    except OSError:
        s = ""
    e = _leggi(BASE / s / "ente.json") if s else None
    if isinstance(e, dict):
        return e
    enti = elenco_enti()
    return enti[0] if enti else None


def scegli_ente(s):
    CONF.mkdir(parents=True, exist_ok=True)
    SCELTO.write_text(s + "\n")


def cartella(ente) -> Path:
    return BASE / ente["sigla"]


def salva_ente(ente):
    """ente: dict con nome, tipo, settore, referente, reti, domini, autorizzato."""
    if not ente.get("sigla"):
        base = sigla(ente.get("nome"))
        s, n = base, 2
        while (BASE / s).exists():
            s = "%s-%d" % (base, n); n += 1
        ente["sigla"] = s
        ente["creato"] = iso()
    ente["reti"] = [r.strip() for r in ente.get("reti", []) if r.strip()]
    ente["domini"] = [d.strip().lower().rstrip(".") for d in ente.get("domini", []) if d.strip()]
    if ente.get("tipo") not in TIPI:
        ente["tipo"] = "importante"
    _scrivi(cartella(ente) / "ente.json", ente)
    scegli_ente(ente["sigla"])
    return ente


# ------------------------------------------------- controlli e storico
def salva_controlli(ente, dati):
    _scrivi(cartella(ente) / "controlli.json", dati)
    sint = {"utc": dati.get("utc"), "dispositivi": dati.get("dispositivi", 0)}
    sint.update(conteggi(dati.get("esiti", [])))
    with open(cartella(ente) / "storico.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(sint, ensure_ascii=False) + "\n")


def controlli(ente):
    return _leggi(cartella(ente) / "controlli.json", {}) or {}


def storico(ente):
    out = []
    try:
        for r in (cartella(ente) / "storico.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(r))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def conteggi(esiti):
    c = {"urgente": 0, "migliorare": 0, "ok": 0}
    for e in esiti:
        c[e.get("livello", "ok")] = c.get(e.get("livello", "ok"), 0) + 1
    return c


def autovalutazione(ente):
    return _leggi(cartella(ente) / "autovalutazione.json", {}) or {}


def salva_autovalutazione(ente, risposte):
    _scrivi(cartella(ente) / "autovalutazione.json", risposte)


def perimetro(ente):
    return _leggi(cartella(ente) / "perimetro.json", {}) or {}


def salva_perimetro(ente, dati):
    _scrivi(cartella(ente) / "perimetro.json", dati)


# -------------------------------------------------------------- incidenti
def incidenti(ente):
    d = cartella(ente) / "incidenti"
    out = []
    if d.is_dir():
        for p in sorted(d.glob("INC-*.json"), reverse=True):
            i = _leggi(p)
            if isinstance(i, dict):
                out.append(i)
    return out


def nuovo_incidente(ente, descrizione, rilevato_utc, sistemi="", dati_personali=False):
    anno = adesso().year
    d = cartella(ente) / "incidenti"
    d.mkdir(parents=True, exist_ok=True)
    n = 1 + len(list(d.glob("INC-%d-*.json" % anno)))
    inc = {"id": "INC-%d-%03d" % (anno, n), "descrizione": descrizione.strip(),
           "rilevato": rilevato_utc, "sistemi": sistemi.strip(),
           "dati_personali": bool(dati_personali), "creato": iso(),
           "inviati": {}, "gdpr": {}, "significativo": {}, "chiuso": False}
    salva_incidente(ente, inc)
    return inc


def salva_incidente(ente, inc):
    _scrivi(cartella(ente) / "incidenti" / (inc["id"] + ".json"), inc)


# Termini dell'art. 25 del D.Lgs. 138/2024 (NIS2) e dell'art. 33 GDPR.
# Il preallarme e la notifica decorrono da quando si e' venuti a conoscenza
# dell'incidente significativo; la relazione finale da quando e' stata
# trasmessa la notifica (se non e' ancora partita, dal suo termine).
def scadenze(inc):
    t0 = da_iso(inc.get("rilevato")) or adesso()
    inv = inc.get("inviati", {})
    notifica = da_iso(inv.get("notifica")) or (t0 + timedelta(hours=72))
    out = [
        ("preallarme", t0 + timedelta(hours=24)),
        ("notifica", t0 + timedelta(hours=72)),
        ("finale", notifica + timedelta(days=30)),
    ]
    if inc.get("dati_personali"):
        out.append(("garante", t0 + timedelta(hours=72)))
    return out


# ---------------------------------- registro delle violazioni (GDPR 33.5)
def _hash(voce):
    v = dict(voce); v.pop("hash", None)
    return hashlib.sha256(json.dumps(v, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def violazioni(ente):
    out = []
    try:
        for r in (cartella(ente) / "violazioni.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(r))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def annota_violazione(ente, dati):
    """Una riga per ogni violazione (anche quelle NON notificate: l'art. 33.5
    chiede di documentarle tutte). Append-only, concatenata."""
    prec = violazioni(ente)
    voce = {"utc": iso()}
    voce.update(dati)
    voce["prec"] = prec[-1]["hash"] if prec else ""
    voce["hash"] = _hash(voce)
    p = cartella(ente) / "violazioni.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(voce, ensure_ascii=False) + "\n")
    return voce


def verifica_violazioni(ente):
    """True se la catena e' integra (nessuna riga cambiata o tolta)."""
    prec = ""
    for v in violazioni(ente):
        if v.get("prec", "") != prec or _hash(v) != v.get("hash"):
            return False
        prec = v["hash"]
    return True


def registra(evento, **dati):
    """Registro incarichi della distro: mai far fallire un'operazione."""
    try:
        from nxs_profiles import registro
        registro.annota(evento, **dati)
    except Exception:            # noqa: BLE001
        pass


def rapporti_dir(ente) -> Path:
    p = cartella(ente) / "rapporti"
    p.mkdir(parents=True, exist_ok=True)
    return p


def timestamp():
    return time.strftime("%Y%m%d-%H%M%S")
