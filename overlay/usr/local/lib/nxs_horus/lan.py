# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""HORUS - sala operativa su piu' postazioni nella rete locale (tappa 3, 2026-12).

SPENTO DI SERIE. Quando la postazione principale lo accende:
  - apre in ingresso SOLO le sue porte (nxs-firewall allow 47231/tcp e
    47232/udp) e le richiude allo spegnimento;
  - risponde alle ricerche in rete (UDP 47232: chi cerca manda "HORUS?",
    la sala risponde col suo nome);
  - accetta connessioni cifrate TLS (certificato creato con openssl alla
    prima accensione, in ~/.config/nxs/horus-lan/) sulla porta 47231;
  - fa entrare solo chi conosce il CODICE a 6 cifre mostrato sullo schermo,
    che cambia ogni 10 minuti (chi e' gia' dentro resta dentro);
  - chi ha il codice entra IN ATTESA: la principale lo fa entrare dandogli
    un RUOLO (A6, 2026-12) oppure lo rifiuta:
        osservatore   guarda selezione, allarmi, coda, sorveglianze e il
                      fascicolo di squadra
        analista      in piu' aggiunge voci al fascicolo di squadra
        responsabile  in piu' toglie voci (restano barrate, con chi e quando)
    Il ruolo lo decide e lo controlla SOLO la principale (squadra.py): una
    postazione unita non puo' darsene uno da sola.
Chi si unisce non apre nessuna porta: la sua HORUS si collega alla sala e
rispecchia lo stato nelle sue pareti.

Limiti dichiarati: il codice e' breve e il certificato non e' firmato da
un'autorita', quindi va usata solo su reti locali di cui ci si fida.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from nxs_horus import sala, squadra

TCP_PORT = 47231
UDP_PORT = 47232
CODE_TTL = 600
DIR = Path.home() / ".config" / "nxs" / "horus-lan"
MAGIC_Q = b"HORUS?1"
MAGIC_A = "HORUS!1"

# Solo per i collaudi: NXS_HORUS_LAN_BIND=127.0.0.1 tiene la sala sul computer
# locale (due HORUS sulla stessa macchina) senza esporre porte in rete.
BIND = os.environ.get("NXS_HORUS_LAN_BIND", "0.0.0.0")

_H = {"httpd": None, "udp": None, "tokens": {}, "code_at": 0, "fp": ""}
_J = {"thread": None, "stop": None}


def _hostname():
    try:
        return socket.gethostname()[:40]
    except OSError:
        return "NexusSec"


# ---------------------------------------------------------------------------
# postazione principale (host)
# ---------------------------------------------------------------------------
def _cert():
    DIR.mkdir(parents=True, exist_ok=True)
    key, crt = DIR / "key.pem", DIR / "cert.pem"
    if not (key.exists() and crt.exists()):
        if not shutil.which("openssl"):
            raise RuntimeError("manca openssl: impossibile creare il certificato TLS")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt",
                        "ec_paramgen_curve:prime256v1", "-nodes", "-days", "3650",
                        "-subj", "/CN=HORUS sala " + _hostname(), "-keyout", str(key),
                        "-out", str(crt)], check=True, capture_output=True, timeout=30)
        key.chmod(0o600)
    der = ssl.PEM_cert_to_DER_cert(crt.read_text())
    _H["fp"] = hashlib.sha256(der).hexdigest()
    return str(crt), str(key)


def _firewall(action):
    """Apre/chiude le porte di HORUS nel firewall NexusSec (se c'e')."""
    fw = shutil.which("nxs-firewall")
    if not fw:
        return True
    ok = True
    for p in ("%d/tcp" % TCP_PORT, "%d/udp" % UDP_PORT):
        try:
            r = subprocess.run([fw, action, p], capture_output=True, timeout=60,
                               stdin=subprocess.DEVNULL)
            ok = ok and r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
    return ok


def _new_code():
    sala.LAN["code"] = "%06d" % secrets.randbelow(1000000)
    _H["code_at"] = time.time()


def _code_tick():
    while sala.LAN["on"]:
        if time.time() - _H["code_at"] >= CODE_TTL:
            _new_code()
            sala._bump("lan")
        time.sleep(5)


def _peers_public():
    sala.LAN["peers"] = [{"id": t[:8], "name": p["name"], "ip": p["ip"], "since": p["since"],
                          "seen": p["seen"], "ruolo": p.get("ruolo") or "", "attesa": not p.get("ruolo")}
                         for t, p in _H["tokens"].items()]


class _LanHandler(BaseHTTPRequestHandler):
    server_version = "HORUS-sala"

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _peer(self):
        t = self.headers.get("X-Horus-Token", "")
        p = _H["tokens"].get(t)
        if p:
            p["seen"] = time.time()
        return p

    def do_GET(self):
        path, _, qs = self.path.partition("?")
        if path != "/lan/state":
            return self._json({"error": "sconosciuto"}, 404)
        peer = self._peer()
        if not peer:
            return self._json({"error": "non autorizzato"}, 403)
        if not peer.get("ruolo"):
            # entrata col codice giusto ma non ancora approvata dalla principale
            return self._json({"attesa": True, "host": _hostname()}, 202)
        q = dict(x.split("=", 1) for x in qs.split("&") if "=" in x)
        try:
            since = int(q.get("since", "0"))
        except ValueError:
            since = 0
        st = sala.state(since, wait=20)
        st = {k: st[k] for k in ("seq", "last", "sel", "alarms", "queue", "watches")}
        st["host"] = _hostname()
        st["ruolo"] = peer.get("ruolo")
        st["squadra"] = squadra.pubblico()
        return self._json(st)

    def do_POST(self):
        try:
            n = min(int(self.headers.get("Content-Length", 0)),
                    2 * 1024 * 1024 if self.path == "/lan/voce" else 4096)
            body = json.loads(self.rfile.read(n).decode() or "{}")
        except (ValueError, json.JSONDecodeError):
            return self._json({"error": "richiesta non valida"}, 400)
        if self.path == "/lan/join":
            time.sleep(0.4)                      # rallenta i tentativi a caso
            code = str(body.get("code") or "").replace(" ", "")
            if not sala.LAN["on"] or not secrets.compare_digest(code, sala.LAN["code"]):
                return self._json({"error": "codice errato"}, 403)
            tok = secrets.token_hex(24)
            nome = str(body.get("name") or "postazione")[:40]
            # nomi distinti: l'autore delle voci deve essere riconoscibile
            usati = {p["name"] for p in _H["tokens"].values()}
            base, i = nome, 2
            while nome in usati:
                nome = "%s (%d)" % (base, i)
                i += 1
            _H["tokens"][tok] = {"name": nome, "ip": self.client_address[0], "since": time.time(),
                                 "seen": time.time(), "ruolo": ""}
            _peers_public()
            sala._bump("lan")
            sala._notify("Una postazione chiede di entrare", "%s (%s): falla entrare dalla Sala operativa → Rete locale"
                         % (nome, self.client_address[0]))
            return self._json({"token": tok, "host": _hostname(), "attesa": True, "nome": nome})
        if self.path in ("/lan/voce", "/lan/rimuovi"):
            p = self._peer()
            if not p or not p.get("ruolo"):
                return self._json({"error": "non autorizzato"}, 403)
            if self.path == "/lan/voce":
                r = squadra.aggiungi(body.get("voci") or [], p["name"], p["ruolo"])
            else:
                r = squadra.rimuovi(str(body.get("id") or ""), p["name"], p["ruolo"], str(body.get("motivo") or ""))
            return self._json(r, 200 if r.get("ok") else 403)
        if self.path == "/lan/leave":
            p = self._peer()
            if p:
                _H["tokens"].pop(self.headers.get("X-Horus-Token", ""), None)
                _peers_public()
                sala._bump("lan")
            return self._json({"ok": True})
        return self._json({"error": "sconosciuto"}, 404)


def _udp_responder():
    s = _H["udp"]
    while sala.LAN["on"]:
        try:
            data, addr = s.recvfrom(256)
        except OSError:
            break
        if data.strip() == MAGIC_Q:
            ans = json.dumps({"m": MAGIC_A, "name": _hostname(), "port": TCP_PORT,
                              "walls": len(sala._load()["walls"])}).encode()
            try:
                s.sendto(ans, addr)
            except OSError:
                pass


def enable():
    if sala.LAN["on"]:
        return sala.lan_public()
    sala.LAN["error"] = ""
    try:
        crt, key = _cert()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(crt, key)
        httpd = ThreadingHTTPServer((BIND, TCP_PORT), _LanHandler)
        httpd.daemon_threads = True
        httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        u.bind((BIND, UDP_PORT))
    except Exception as e:               # noqa: BLE001 - mostrato nella UI
        sala.LAN["error"] = str(e)[:200]
        return sala.lan_public()
    _H["httpd"], _H["udp"] = httpd, u
    sala.LAN.update(on=True, port=TCP_PORT)
    _new_code()
    if BIND != "127.0.0.1" and not _firewall("allow"):
        sala.LAN["error"] = "firewall"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    threading.Thread(target=_udp_responder, daemon=True).start()
    threading.Thread(target=_code_tick, daemon=True).start()
    sala._bump("lan")
    return sala.lan_public()


def disable():
    sala.LAN.update(on=False, code="", peers=[])
    _H["tokens"].clear()
    for k in ("httpd",):
        if _H[k]:
            try:
                _H[k].shutdown()
                _H[k].server_close()
            except Exception:            # noqa: BLE001
                pass
            _H[k] = None
    if _H["udp"]:
        try:
            _H["udp"].close()
        except OSError:
            pass
        _H["udp"] = None
    if BIND != "127.0.0.1":
        _firewall("deny")
    sala._bump("lan")
    return sala.lan_public()


def approva(pid, ruolo):
    """Fa entrare una postazione in attesa (o cambia il ruolo di una gia' dentro)."""
    if ruolo not in squadra.RUOLI:
        return {"error": "ruolo non valido"}
    trovata = False
    for t, p in _H["tokens"].items():
        if t[:8] == pid:
            p["ruolo"] = ruolo
            trovata = True
    if not trovata:
        return {"error": "postazione non trovata"}
    _peers_public()
    sala._bump("lan")
    return sala.lan_public()


def kick(pid):
    for t in list(_H["tokens"]):
        if t[:8] == pid:
            _H["tokens"].pop(t, None)
    _peers_public()
    sala._bump("lan")
    return sala.lan_public()


# ---------------------------------------------------------------------------
# postazione che si unisce (client)
# ---------------------------------------------------------------------------
def discover(timeout=2.5):
    """Cerca le sale HORUS nella rete locale (broadcast UDP, risposte dirette)."""
    found = {}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.settimeout(0.3)
        end = time.time() + timeout
        nxt = 0.0
        while time.time() < end:
            if time.time() >= nxt:
                for dst in ("255.255.255.255", "<broadcast>"):
                    try:
                        s.sendto(MAGIC_Q, (dst, UDP_PORT))
                        break
                    except OSError:
                        continue
                nxt = time.time() + 0.8
            try:
                data, addr = s.recvfrom(512)
            except (socket.timeout, OSError):
                continue
            try:
                d = json.loads(data.decode())
            except ValueError:
                continue
            if d.get("m") == MAGIC_A:
                found[addr[0]] = {"ip": addr[0], "name": str(d.get("name"))[:40],
                                  "port": int(d.get("port") or TCP_PORT), "walls": d.get("walls")}
    finally:
        s.close()
    return {"rooms": sorted(found.values(), key=lambda r: r["name"])}


def _ctx_client():
    # Certificato autofirmato della sala: niente autorita' da verificare. Si
    # ricorda l'impronta alla prima connessione e si rifiuta se cambia.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def _req(ip, port, method, path, body=None, token="", timeout=30):
    import http.client
    c = http.client.HTTPSConnection(ip, port, timeout=timeout, context=_ctx_client())
    try:
        data = json.dumps(body or {}).encode() if method == "POST" else None
        h = {"Content-Type": "application/json"}
        if token:
            h["X-Horus-Token"] = token
        c.request(method, path, body=data, headers=h)
        # impronta del certificato PRIMA di leggere la risposta (poi il socket si chiude)
        fp = hashlib.sha256(c.sock.getpeercert(binary_form=True)).hexdigest() if c.sock else ""
        r = c.getresponse()
        return r.status, json.loads(r.read().decode() or "{}"), fp
    finally:
        c.close()


def _known_fp(ip):
    try:
        return json.loads((DIR / "sale-note.json").read_text()).get(ip, "")
    except (OSError, ValueError):
        return ""


def _remember_fp(ip, fp):
    DIR.mkdir(parents=True, exist_ok=True)
    p = DIR / "sale-note.json"
    try:
        d = json.loads(p.read_text())
    except (OSError, ValueError):
        d = {}
    d[ip] = fp
    p.write_text(json.dumps(d))


def join(ip, port, code, name=""):
    if sala.LAN["on"]:
        return {"error": "Questa postazione sta gia' condividendo la sua sala."}
    leave()
    try:
        st, d, fp = _req(ip, int(port or TCP_PORT), "POST", "/lan/join",
                         {"code": code, "name": name or _hostname()})
    except Exception as e:               # noqa: BLE001
        return {"error": "sala non raggiungibile: %s" % e}
    if st != 200 or not d.get("token"):
        return {"error": d.get("error") or "accesso rifiutato"}
    old = _known_fp(ip)
    if old and old != fp:
        return {"error": "il certificato della sala e' cambiato: per sicurezza non mi collego"}
    _remember_fp(ip, fp)
    stop = threading.Event()
    info = {"ip": ip, "port": int(port or TCP_PORT), "token": d["token"], "host": d.get("host") or ip,
            "since": time.time(), "ok": True, "fp": fp[:16]}
    sala.LAN["joined"] = {k: info[k] for k in ("ip", "host", "since", "ok", "fp")}
    sala.LAN["joined"].update(attesa=True, ruolo="", nome=d.get("nome") or name)

    def mirror():
        since = 0
        while not stop.is_set():
            try:
                code_, st_, _fp = _req(info["ip"], info["port"], "GET",
                                       "/lan/state?since=%d" % since, token=info["token"], timeout=30)
                if code_ == 403:
                    sala.LAN["joined"] = None
                    sala.REMOTE.clear()
                    sala._bump("lan")
                    return
                if code_ == 202:                 # in attesa di approvazione
                    if not sala.LAN["joined"].get("attesa"):
                        sala.LAN["joined"]["attesa"] = True
                        sala._bump("lan")
                    sala.LAN["joined"]["ok"] = True
                    stop.wait(2)
                    continue
                cambiato = sala.LAN["joined"].get("attesa") or sala.LAN["joined"].get("ruolo") != st_.get("ruolo")
                sala.LAN["joined"]["attesa"] = False
                sala.LAN["joined"]["ruolo"] = st_.get("ruolo") or ""
                if cambiato:
                    sala._bump("lan")
                since = st_.get("seq", since)
                sala.REMOTE.clear()
                sala.REMOTE.update(st_)
                sala.LAN["joined"]["ok"] = True
                sala._bump("remote")
            except Exception:            # noqa: BLE001 - rete: riprova
                if sala.LAN["joined"]:
                    sala.LAN["joined"]["ok"] = False
                stop.wait(3)

    _J["stop"] = stop
    _J["info"] = info
    _J["thread"] = threading.Thread(target=mirror, daemon=True)
    _J["thread"].start()
    sala._bump("lan")
    return sala.lan_public()


def _alla_principale(path, body):
    info = _J.get("info")
    if not info:
        return {"error": "non sei in una sala"}
    try:
        _code, d, fp = _req(info["ip"], info["port"], "POST", path, body, token=info["token"], timeout=60)
    except Exception as e:               # noqa: BLE001
        return {"error": "sala non raggiungibile: %s" % e}
    if fp and fp[:16] != (sala.LAN.get("joined") or {}).get("fp"):
        return {"error": "il certificato della sala e' cambiato: per sicurezza non invio"}
    return d


def invia_voci(voci):
    return _alla_principale("/lan/voce", {"voci": voci})


def togli_voce(vid, motivo=""):
    return _alla_principale("/lan/rimuovi", {"id": vid, "motivo": motivo})


def leave():
    if _J.get("stop"):
        _J["stop"].set()
        info = _J.get("info") or {}
        try:
            _req(info["ip"], info["port"], "POST", "/lan/leave", token=info["token"], timeout=5)
        except Exception:                # noqa: BLE001
            pass
    _J.update(thread=None, stop=None, info=None)
    sala.LAN["joined"] = None
    sala.REMOTE.clear()
    sala._bump("lan")
    return sala.lan_public()
