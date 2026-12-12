# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""HORUS - sala operativa (2026-12).

Tappa 1  pareti (una per schermo) composte da riquadri; disposizioni salvate
         con un nome; riapertura all'avvio.
Tappa 2  le pareti lavorano insieme: selezione condivisa (long-poll su
         /api/sala/state), coda dell'analista, sorveglianze con allarmi
         (avviso sul desktop + parete che lampeggia).
Tappa 3  piu' postazioni nella stessa rete locale (lan.py): spento di serie.

Tutto lo stato sta in memoria + ~/.config/nxs/horus-sala.json (pareti,
disposizioni, sorveglianze) e horus-sala-coda.json (coda dell'analista).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

CONF = Path.home() / ".config" / "nxs"
F_CONF = CONF / "horus-sala.json"
F_QUEUE = CONF / "horus-sala-coda.json"

# Riquadri disponibili (le etichette nelle 5 lingue sono nella UI)
TILES = ("map", "alarms", "cyber", "actor", "news", "clocks", "queue", "case",
         "quakes", "ransom", "watches")

# Pareti di serie: si possono modificare (riquadri) e se ne possono creare altre
DEFAULT_WALLS = {
    "minacce": {"name": "Minacce", "icon": "🛡", "vista": "minacce",
                "tiles": [{"t": "map", "big": 1}, {"t": "alarms"}, {"t": "cyber"},
                          {"t": "actor"}, {"t": "ransom"}]},
    "geoint": {"name": "GEOINT", "icon": "🌍", "vista": "trasporti",
               "tiles": [{"t": "map", "big": 1}, {"t": "quakes"}, {"t": "clocks"}, {"t": "alarms"}]},
    "notizie": {"name": "Notizie e Social", "icon": "📰", "vista": "geopolitica",
                "tiles": [{"t": "news", "big": 1}, {"t": "map"}, {"t": "clocks"}, {"t": "alarms"}]},
    "analisi": {"name": "Analisi", "icon": "🔬", "vista": "completa",
                "tiles": [{"t": "case", "big": 1}, {"t": "queue"}, {"t": "watches"}, {"t": "actor"}]},
}

_LOCK = threading.RLock()
_COND = threading.Condition(_LOCK)
_STATE = {"seq": 1, "sel": None, "alarms": [], "queue_seq": 1}
_CONF_CACHE = {}
_QUEUE = []
# Gancio verso lan.py (impostato da lan.py): notifica le postazioni collegate
ON_CHANGE = []


# ---------------------------------------------------------------------------
# configurazione su disco
# ---------------------------------------------------------------------------
def _load():
    if _CONF_CACHE:
        return _CONF_CACHE
    try:
        d = json.loads(F_CONF.read_text())
    except (OSError, ValueError):
        d = {}
    walls = dict(DEFAULT_WALLS)
    walls.update(d.get("walls") or {})
    _CONF_CACHE.update({"walls": walls, "layouts": d.get("layouts") or {},
                        "autostart": d.get("autostart") or "",
                        "watches": d.get("watches") or [], "lan": d.get("lan") or {}})
    try:
        _QUEUE[:] = json.loads(F_QUEUE.read_text())
    except (OSError, ValueError):
        pass
    return _CONF_CACHE


def _save():
    CONF.mkdir(parents=True, exist_ok=True)
    tmp = F_CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(_CONF_CACHE, ensure_ascii=False, indent=1))
    tmp.replace(F_CONF)


def _save_queue():
    CONF.mkdir(parents=True, exist_ok=True)
    tmp = F_QUEUE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_QUEUE[-300:], ensure_ascii=False))
    tmp.replace(F_QUEUE)


def _bump(kind):
    """Qualcosa e' cambiato: sveglia tutte le pareti in attesa."""
    with _COND:
        _STATE["seq"] += 1
        _STATE["last"] = kind
        _COND.notify_all()
    for fn in list(ON_CHANGE):
        try:
            fn(kind)
        except Exception:                # noqa: BLE001
            pass


def _clean_id(s, n=32):
    return re.sub(r"[^a-z0-9_-]", "", str(s or "").lower())[:n]


def _txt(s, n=300):
    return str(s or "").strip()[:n]


# ---------------------------------------------------------------------------
# schermi
# ---------------------------------------------------------------------------
SCREENS = None       # gancio di app.py (Gdk): lista di {n, x, y, w, h, name, primary}


def screens():
    if SCREENS:
        try:
            s = SCREENS()
            if s:
                return s
        except Exception:                # noqa: BLE001
            pass
    # Ripiego: xrandr --listmonitors   " 0: +*eDP-1 1920/344x1080/194+0+0  eDP-1"
    out = []
    try:
        txt = subprocess.run(["xrandr", "--listmonitors"], capture_output=True, text=True,
                             timeout=5).stdout
        for line in txt.splitlines():
            m = re.match(r"\s*(\d+):\s+\+?(\*?)(\S+)\s+(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)", line)
            if m:
                out.append({"n": int(m.group(1)), "primary": bool(m.group(2)), "name": m.group(3),
                            "w": int(m.group(4)), "h": int(m.group(5)),
                            "x": int(m.group(6)), "y": int(m.group(7))})
    except (OSError, subprocess.SubprocessError):
        pass
    return out


def proposal(scr):
    """Disposizione proposta: una parete per schermo, da sinistra a destra."""
    order = ["minacce", "geoint", "notizie", "analisi"]
    # Schermi DUPLICATI (stessa posizione: immagine clonata) contano come uno solo
    uniq, seen = [], set()
    for m in sorted(scr, key=lambda m: (m["x"], m["y"], m["n"])):
        k = (m["x"], m["y"])
        if k not in seen:
            seen.add(k)
            uniq.append(m)
    if len(uniq) == 1:
        order = ["minacce"]
    elif len(uniq) == 2:
        order = ["minacce", "geoint"]
    return [{"monitor": m["n"], "wall": order[i % len(order)]} for i, m in enumerate(uniq)]


# ---------------------------------------------------------------------------
# stato condiviso (long-poll)
# ---------------------------------------------------------------------------
def state(since=0, wait=0.0):
    """Ritorna lo stato se seq > since; altrimenti aspetta fino a `wait` secondi."""
    deadline = time.time() + max(0.0, min(wait, 25.0))
    with _COND:
        while _STATE["seq"] <= since and time.time() < deadline:
            _COND.wait(timeout=max(0.05, deadline - time.time()))
        return snapshot()


def snapshot():
    c = _load()
    with _LOCK:
        if LAN["joined"] and REMOTE:
            # Postazione unita a una sala: si vede lo stato della principale (solo guardare)
            return {"seq": _STATE["seq"], "last": _STATE.get("last", ""), "sel": REMOTE.get("sel"),
                    "alarms": REMOTE.get("alarms") or [], "queue": REMOTE.get("queue") or [],
                    "watches": REMOTE.get("watches") or [], "lan": lan_public(), "readonly": True,
                    "squadra": REMOTE.get("squadra") or {"on": False}, "ruolo": REMOTE.get("ruolo") or ""}
        if LAN["joined"]:
            # unita ma in attesa di approvazione: niente stato della principale
            return {"seq": _STATE["seq"], "last": _STATE.get("last", ""), "sel": None, "alarms": [],
                    "queue": [], "watches": [], "lan": lan_public(), "readonly": True,
                    "squadra": {"on": False}, "ruolo": ""}
        from nxs_horus import squadra
        return {"seq": _STATE["seq"], "last": _STATE.get("last", ""), "sel": _STATE["sel"],
                "alarms": _STATE["alarms"][-60:], "queue": _QUEUE[-120:],
                "watches": c["watches"], "lan": lan_public(), "readonly": False,
                "squadra": squadra.pubblico(), "ruolo": "principale"}


def readonly():
    """True se questa postazione e' unita alla sala di un'altra (solo guardare)."""
    return bool(LAN["joined"])


def select(body, origin="locale"):
    kind = _clean_id(body.get("kind"), 16)
    if not kind:
        with _LOCK:
            _STATE["sel"] = None
        _bump("sel")
        return {"ok": True}
    sel = {"kind": kind, "id": _txt(body.get("id"), 80), "name": _txt(body.get("name"), 120),
           "from": _txt(body.get("from"), 40) or origin, "at": time.time()}
    for k in ("lat", "lon"):
        try:
            if body.get(k) is not None:
                sel[k] = float(body[k])
        except (TypeError, ValueError):
            pass
    with _LOCK:
        _STATE["sel"] = sel
    _bump("sel")
    return {"ok": True, "sel": sel}


# ---------------------------------------------------------------------------
# pareti e disposizioni
# ---------------------------------------------------------------------------
def config():
    c = _load()
    return {"walls": c["walls"], "layouts": c["layouts"], "autostart": c["autostart"],
            "tiles": list(TILES), "screens": screens(), "proposal": proposal(screens() or
            [{"n": 0, "x": 0, "y": 0, "w": 1920, "h": 1080}])}


def save_wall(body):
    c = _load()
    wid = _clean_id(body.get("id")) or ("parete-" + uuid.uuid4().hex[:6])
    tiles = []
    for t in body.get("tiles") or []:
        if isinstance(t, dict) and t.get("t") in TILES:
            tiles.append({"t": t["t"], "big": 1 if t.get("big") else 0})
    w = {"name": _txt(body.get("name"), 40) or wid, "icon": _txt(body.get("icon"), 4) or "🖥",
         "vista": _clean_id(body.get("vista"), 16) or "completa", "tiles": tiles[:12]}
    with _LOCK:
        c["walls"][wid] = w
        _save()
    _bump("walls")
    return {"ok": True, "id": wid, "wall": w}


def delete_wall(wid):
    c = _load()
    wid = _clean_id(wid)
    with _LOCK:
        if wid in DEFAULT_WALLS:
            c["walls"][wid] = dict(DEFAULT_WALLS[wid])        # "elimina" = ripristina
        else:
            c["walls"].pop(wid, None)
        _save()
    _bump("walls")
    return {"ok": True}


def save_layout(body):
    c = _load()
    name = _txt(body.get("name"), 40)
    if not name:
        return {"error": "nome mancante"}
    items = []
    for it in body.get("items") or []:
        try:
            items.append({"monitor": int(it["monitor"]), "wall": _clean_id(it["wall"])})
        except (KeyError, TypeError, ValueError):
            continue
    with _LOCK:
        c["layouts"][name] = items
        if body.get("autostart") is not None:
            c["autostart"] = name if body.get("autostart") else ""
        _save()
    return {"ok": True}


def delete_layout(name):
    c = _load()
    with _LOCK:
        c["layouts"].pop(name, None)
        if c["autostart"] == name:
            c["autostart"] = ""
        _save()
    return {"ok": True}


def set_autostart(name):
    c = _load()
    with _LOCK:
        c["autostart"] = name if name in c["layouts"] else ""
        _save()
    return {"ok": True, "autostart": c["autostart"]}


def autostart_items():
    c = _load()
    return c["layouts"].get(c["autostart"]) if c["autostart"] else None


# ---------------------------------------------------------------------------
# coda dell'analista
# ---------------------------------------------------------------------------
def queue_add(body, origin="locale"):
    it = {"id": uuid.uuid4().hex[:10], "title": _txt(body.get("title"), 200) or "?",
          "detail": _txt(body.get("detail"), 600), "note": _txt(body.get("note"), 400),
          "from": _txt(body.get("from"), 40) or origin, "at": time.time(), "status": "new",
          "who": ""}
    for k in ("lat", "lon"):
        try:
            if body.get(k) is not None:
                it[k] = float(body[k])
        except (TypeError, ValueError):
            pass
    if body.get("actor"):
        it["actor"] = _txt(body.get("actor"), 80)
    with _LOCK:
        _load()
        _QUEUE.append(it)
        _save_queue()
    _bump("queue")
    return {"ok": True, "item": it}


def queue_set(body):
    iid = _txt(body.get("id"), 20)
    st = body.get("status")
    with _LOCK:
        _load()
        for it in _QUEUE:
            if it["id"] == iid:
                if st in ("new", "taken", "done"):
                    it["status"] = st
                if body.get("who") is not None:
                    it["who"] = _txt(body.get("who"), 40)
                if body.get("note") is not None:
                    it["note"] = _txt(body.get("note"), 400)
                break
        else:
            return {"error": "voce non trovata"}
        if st == "delete":
            _QUEUE[:] = [x for x in _QUEUE if x["id"] != iid]
        _save_queue()
    _bump("queue")
    return {"ok": True}


# ---------------------------------------------------------------------------
# sorveglianze e allarmi
# ---------------------------------------------------------------------------
# Tipi (frasi pronte nella UI):
#   ransom   nuova vittima ransomware      [dove: country|europe|world|area]
#   news     parola/gruppo nelle notizie   [q]
#   quake    terremoto >= M                [dove, mag]
#   flight   aereo entra nell'area          [area]
#   ioc      IP/dominio nei feed minacce    [q]
#   port     porta degli honeypot tra le 10 piu' attaccate [port]
WATCH_TYPES = ("ransom", "news", "quake", "flight", "ioc", "port", "wifi")
EUROPE = (34.0, -25.0, 72.0, 45.0)
ITALY = (35.4, 6.6, 47.1, 18.6)


def watch_add(body):
    c = _load()
    t = body.get("type")
    if t not in WATCH_TYPES:
        return {"error": "tipo non valido"}
    w = {"id": uuid.uuid4().hex[:8], "type": t, "on": True, "q": _txt(body.get("q"), 80),
         "where": _clean_id(body.get("where"), 12) or "world", "country": _txt(body.get("country"), 2).upper(),
         "label": _txt(body.get("label"), 160), "seen": [], "created": time.time()}
    try:
        w["mag"] = float(body.get("mag") or 5)
    except (TypeError, ValueError):
        w["mag"] = 5.0
    area = body.get("area")
    if isinstance(area, list) and len(area) == 4:
        try:
            w["area"] = [float(x) for x in area]
        except (TypeError, ValueError):
            pass
    with _LOCK:
        c["watches"].append(w)
        _save()
    _bump("watches")
    _WAKE.set()
    return {"ok": True, "watch": w}


def watch_set(body):
    c = _load()
    wid = _txt(body.get("id"), 12)
    with _LOCK:
        if body.get("delete"):
            c["watches"] = [w for w in c["watches"] if w["id"] != wid]
        else:
            for w in c["watches"]:
                if w["id"] == wid:
                    w["on"] = bool(body.get("on"))
        _save()
    _bump("watches")
    return {"ok": True}


def alarm_ack(aid):
    with _LOCK:
        for a in _STATE["alarms"]:
            if aid in ("*", a["id"]):
                a["seen"] = True
    _bump("alarms")
    return {"ok": True}


def _alarm(w, title, detail="", lat=None, lon=None, extra=None):
    a = {"id": uuid.uuid4().hex[:10], "watch": w["id"], "type": w["type"], "title": title[:200],
         "detail": detail[:400], "at": time.time(), "seen": False}
    if lat is not None and lon is not None:
        a["lat"], a["lon"] = lat, lon
    if extra:
        a.update(extra)
    with _LOCK:
        _STATE["alarms"].append(a)
        _STATE["alarms"] = _STATE["alarms"][-200:]
    _bump("alarms")
    _notify(title, detail)


def _notify(title, body):
    """Avviso sul desktop (libnotify) + suono, se disponibili. Mai bloccante."""
    if os.environ.get("NXS_HORUS_NO_NOTIFY"):
        return
    ns = shutil.which("notify-send")
    if ns:
        try:
            subprocess.Popen([ns, "-a", "HORUS", "-i", "nxs-horus", "-u", "critical",
                              "HORUS · " + title, body], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass
    for snd in (["canberra-gtk-play", "-i", "dialog-warning"],
                ["paplay", "/usr/share/sounds/freedesktop/stereo/dialog-warning.oga"]):
        if shutil.which(snd[0]) and (len(snd) < 3 or snd[0] != "paplay" or os.path.exists(snd[1])):
            try:
                subprocess.Popen(snd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
            except OSError:
                pass
            break


def _in_box(lat, lon, box):
    return box[0] <= lat <= box[2] and box[1] <= lon <= box[3]


def _where_ok(w, lat, lon, country=""):
    wh = w.get("where") or "world"
    if wh == "world":
        return True
    if wh == "europe":
        return lat is not None and _in_box(lat, lon, EUROPE)
    if wh == "italy":
        return (country or "").upper() == "IT" or (lat is not None and _in_box(lat, lon, ITALY))
    if wh == "country":
        return (country or "").upper() == w.get("country")
    if wh == "area" and w.get("area") and lat is not None:
        return _in_box(lat, lon, w["area"])
    return False


_WAKE = threading.Event()
_PORT = {"p": None}


def _local(path, timeout=60):
    import urllib.request
    url = "http://127.0.0.1:%d/%s" % (_PORT["p"], path.lstrip("/"))
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _row(props, key):
    for r in props.get("rows") or []:
        if r and r[0] == key:
            return r[1] or ""
    return ""


def _check(w):
    """Controlla una sorveglianza; ritorna le nuove chiavi viste."""
    seen = set(w.get("seen") or [])
    first = not w.get("primed")
    new = []
    t = w["type"]
    if t == "ransom":
        for f in _local("api/feed/ransomware").get("features", []):
            p = f.get("properties", {})
            key = (p.get("t") or "") + "|" + (p.get("actor") or "")
            if key in seen:
                continue
            lon, lat = f["geometry"]["coordinates"][:2]
            paese = _row(p, "Paese")
            cc = ""
            if w.get("where") in ("country", "italy"):
                cc = w.get("country") or "IT"
                if not _where_ok(w, lat, lon, cc if paese and _country_match(paese, cc) else ""):
                    seen.add(key)
                    continue
            elif not _where_ok(w, lat, lon):
                seen.add(key)
                continue
            seen.add(key)
            new.append(key)
            if not first:
                sett = _row(p, "Settore")
                _alarm(w, "Nuova vittima ransomware: %s" % (p.get("t") or "?"),
                       " · ".join(x for x in (paese, sett, p.get("actor")) if x), lat, lon,
                       {"actor": p.get("actor") or ""})
    elif t in ("news",):
        q = w.get("q") or ""
        d = _local("api/news?q=" + _urlq(q) + "&df=d", timeout=60)
        for a in (d.get("articles") or d.get("items") or [])[:60]:
            title = a.get("title") or ""
            key = (a.get("url") or title)[:200]
            if key in seen:
                continue
            seen.add(key)
            if q and q.lower() not in (title + " " + (a.get("description") or "")).lower():
                continue
            new.append(key)
            if not first:
                _alarm(w, "«%s» nelle notizie" % q, title, extra={"url": a.get("url") or ""})
    elif t == "quake":
        for f in _local("api/feed/quakes").get("features", []):
            p = f.get("properties", {})
            mag = p.get("mag")
            try:
                mag = float(mag)
            except (TypeError, ValueError):
                continue
            key = str(f.get("id") or p.get("code") or p.get("time"))
            if key in seen:
                continue
            seen.add(key)
            lon, lat = f["geometry"]["coordinates"][:2]
            if mag < float(w.get("mag") or 5) or not _where_ok(w, lat, lon):
                continue
            new.append(key)
            if not first:
                _alarm(w, "Terremoto M %.1f" % mag, p.get("place") or "", lat, lon)
    elif t == "flight":
        box = w.get("area")
        if not box:
            return seen, new
        d = _local("api/area?lamin=%s&lomin=%s&lamax=%s&lomax=%s" % tuple(box), timeout=60)
        fl = d.get("flights") or {}
        flights = (fl.get("states") if isinstance(fl, dict) else fl) or []
        for s in flights:
            cs = (s[1] if isinstance(s, list) and len(s) > 1 else (s.get("callsign") if isinstance(s, dict) else "")) or ""
            cs = cs.strip()
            if not cs or cs in seen:
                continue
            seen.add(cs)
            new.append(cs)
            if not first:
                _alarm(w, "Aereo nell'area sorvegliata: %s" % cs, w.get("label") or "")
    elif t == "ioc":
        q = (w.get("q") or "").lower()
        if q:
            for fid in ("c2", "attackers"):
                for f in _local("api/feed/" + fid).get("features", []):
                    p = f.get("properties", {})
                    blob = json.dumps(p).lower()
                    if q in blob:
                        key = fid + "|" + q
                        if key not in seen:
                            seen.add(key)
                            new.append(key)
                            lon, lat = f["geometry"]["coordinates"][:2]
                            # un indicatore presente va segnalato subito, anche al primo giro
                            _alarm(w, "Indicatore nei feed delle minacce: %s" % w["q"],
                                   p.get("t") or fid, lat, lon)
    elif t == "wifi":
        # rete Wi-Fi (reti.py): nuova fonte o nuova posizione nell'archivio LOCALE
        # (importazioni di scansioni/dischi, ricerche WiGLE fatte dall'utente)
        q = (w.get("q") or "").strip()
        if q:
            for g in _local("api/reti/vista?q=" + _urlq(q)).get("reti", []):
                for a in g.get("avvistamenti") or []:
                    key = "%s|%s|%s|%s" % (a.get("fonte"), a.get("ultima"), a.get("lat"), a.get("lon"))
                    if key in seen:
                        continue
                    seen.add(key)
                    new.append(key)
                    if not first:
                        _alarm(w, "Rete Wi-Fi vista di nuovo: %s" % (g.get("ssid") or g.get("bssid") or q),
                               " · ".join(x for x in (a.get("fonte"), a.get("ultima")) if x),
                               a.get("lat"), a.get("lon"))
    elif t == "port":
        port = str(w.get("q") or "").strip()
        d = _local("api/cyber")
        top = [str(x.get("port") if isinstance(x, dict) else x[0]) for x in (d.get("ports") or [])[:10]]
        key = "top10"
        if port in top and key not in seen:
            seen.add(key)
            new.append(key)
            _alarm(w, "Porta %s tra le 10 più attaccate" % port, "SANS ISC DShield")
        elif port not in top:
            seen.discard(key)
    return seen, new


def _country_match(name, cc):
    return cc == "IT" and name.lower() in ("italia", "italy") or name.upper() == cc


def _urlq(s):
    import urllib.parse
    return urllib.parse.quote(s)


def _loop():
    while True:
        _WAKE.wait(timeout=300)          # ogni 5 minuti (o subito dopo una nuova)
        _WAKE.clear()
        if not _PORT["p"]:
            continue
        c = _load()
        for w in list(c["watches"]):
            if not w.get("on"):
                continue
            try:
                seen, _new = _check(w)
            except Exception:            # noqa: BLE001 - rete assente: riprova al giro dopo
                continue
            with _LOCK:
                w["seen"] = list(seen)[-800:]
                w["primed"] = True
                w["checked"] = time.time()
        with _LOCK:
            _save()
        _bump("watches")


def start(port):
    """Avviato dal server: thread delle sorveglianze."""
    _PORT["p"] = port
    _load()
    threading.Thread(target=_loop, daemon=True, name="horus-sorveglianze").start()
    _WAKE.set()


# ---------------------------------------------------------------------------
# rete locale (stato pubblico; il motore e' in lan.py)
# ---------------------------------------------------------------------------
LAN = {"on": False, "code": "", "peers": [], "joined": None, "port": None, "error": ""}
REMOTE = {}          # ultimo stato ricevuto dalla sala a cui ci si e' uniti (lan.py)


def lan_public():
    return {"on": LAN["on"], "code": LAN["code"] if LAN["on"] else "", "peers": LAN["peers"],
            "joined": LAN["joined"], "error": LAN["error"]}
