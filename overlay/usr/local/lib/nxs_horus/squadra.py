# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""FASCICOLO DI SQUADRA (punto A6, 2026-12).

Vive sulla postazione PRINCIPALE della sala (quella che condivide in rete
locale, lan.py). Le postazioni unite lo vedono e, secondo il RUOLO che la
principale ha dato loro all'ingresso, lo modificano:

    osservatore   guarda soltanto
    analista      aggiunge voci (l'autore e' il nome della sua postazione,
                  deciso dalla principale, non dichiarato da chi scrive)
    responsabile  aggiunge e toglie voci

Una voce tolta NON sparisce: resta barrata con chi l'ha tolta, quando e
perche' (traccia di chi ha fatto cosa, come in un registro). Le prove (A1)
restano sul computer di chi le ha raccolte: nel fascicolo di squadra ci sono
il loro identificativo e la loro impronta sha256, verificabili dopo.

File: ~/.config/nxs/horus-lan/fascicolo-squadra.json
"""
import json
import threading
import time
import uuid
from pathlib import Path

from nxs_horus import sala

FILE = Path.home() / ".config" / "nxs" / "horus-lan" / "fascicolo-squadra.json"
RUOLI = ("osservatore", "analista", "responsabile")
MAX_VOCI = 2000
_LOCK = threading.Lock()
_D = {}


def _t(x, n):
    return str(x or "").strip()[:n]


def _carica():
    if not _D:
        try:
            d = json.loads(FILE.read_text())
            if isinstance(d, dict):
                _D.update(d)
        except (OSError, ValueError):
            pass
        _D.setdefault("on", False)
        _D.setdefault("voci", [])
    return _D


def _salva():
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_D, ensure_ascii=False))
    tmp.replace(FILE)


def pulisci_voce(v):
    """Solo i campi che servono, con limiti: arriva anche dalla rete."""
    if not isinstance(v, dict):
        return None
    out = {"type": _t(v.get("type"), 24) or "nota", "title": _t(v.get("title"), 300),
           "detail": _t(v.get("detail"), 8000), "target": _t(v.get("target"), 300),
           "iso": _t(v.get("iso"), 40), "orig": _t(v.get("orig"), 120)}
    if not out["title"]:
        return None
    if isinstance(v.get("tags"), list):
        out["tags"] = [_t(x, 40) for x in v["tags"][:12]]
    for k in ("lat", "lon"):
        if isinstance(v.get(k), (int, float)):
            out[k] = float(v[k])
    val = v.get("val")
    if isinstance(val, dict):
        out["val"] = {"fonte": _t(val.get("fonte"), 1).upper(), "cred": _t(val.get("cred"), 1)}
    pr = []
    for p in (v.get("prove") or [])[:40]:
        if isinstance(p, dict) and p.get("id"):
            pr.append({"id": _t(p["id"], 60), "sha256": _t(p.get("sha256"), 64), "fonte": _t(p.get("fonte"), 200)})
    if pr:
        out["prove"] = pr
    return out


def pubblico():
    d = _carica()
    if not d.get("on"):
        return {"on": False}
    return {"on": True, "titolo": d.get("titolo", ""), "creato": d.get("creato"), "da": d.get("da", ""),
            "voci": d["voci"][-MAX_VOCI:]}


def avvia(titolo, voci, autore):
    with _LOCK:
        d = _carica()
        if d.get("on"):
            return {"error": "c'è già un fascicolo di squadra aperto"}
        d.clear()
        d.update(on=True, titolo=_t(titolo, 200) or "Fascicolo di squadra", creato=time.time(),
                 da=_t(autore, 40), voci=[])
        for v in (voci or [])[:MAX_VOCI]:
            _aggiungi(v, autore, "principale")
        _salva()
    sala._bump("squadra")
    return {"ok": True, "squadra": pubblico()}


def chiudi():
    with _LOCK:
        d = _carica()
        if d.get("on"):
            # si archivia, non si cancella: una sala chiusa resta consultabile
            arch = FILE.with_name("fascicolo-squadra-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
            try:
                arch.write_text(json.dumps(d, ensure_ascii=False))
            except OSError:
                pass
        d.clear()
        d.update(on=False, voci=[])
        _salva()
    sala._bump("squadra")
    return {"ok": True}


def _aggiungi(v, autore, ruolo):
    v = pulisci_voce(v)
    if not v:
        return None
    d = _carica()
    if len(d["voci"]) >= MAX_VOCI:
        return None
    if v.get("orig") and any(x.get("orig") == v["orig"] and x.get("autore") == autore for x in d["voci"]):
        return "doppia"
    v.update(id=uuid.uuid4().hex[:10], autore=_t(autore, 40) or "?", ruolo=ruolo, quando=time.time())
    d["voci"].append(v)
    return v["id"]


def aggiungi(voci, autore, ruolo):
    if ruolo not in ("analista", "responsabile", "principale"):
        return {"error": "il tuo ruolo non permette di aggiungere voci"}
    with _LOCK:
        if not _carica().get("on"):
            return {"error": "nessun fascicolo di squadra aperto"}
        ids = [i for i in (_aggiungi(v, autore, ruolo) for v in (voci or [])[:200]) if i]
        _salva()
    sala._bump("squadra")
    return {"ok": True, "aggiunte": len([i for i in ids if i != "doppia"]), "doppie": ids.count("doppia")}


def rimuovi(vid, chi, ruolo, motivo=""):
    if ruolo not in ("responsabile", "principale"):
        return {"error": "solo un responsabile può togliere voci"}
    with _LOCK:
        for v in _carica()["voci"]:
            if v.get("id") == vid:
                if v.get("rimossa"):
                    return {"error": "voce già tolta"}
                v["rimossa"] = {"da": _t(chi, 40), "quando": time.time(), "motivo": _t(motivo, 300)}
                _salva()
                break
        else:
            return {"error": "voce non trovata"}
    sala._bump("squadra")
    return {"ok": True}
