# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""HORUS - finestre GTK3 + WebKit2.

Avvia il backend locale (server.py) su 127.0.0.1 con porta effimera e apre la
SPA in una WebView. Stesso stack del NexusSec Browser (GTK3 + webkit2gtk-4.1),
gia' preinstallato nella base: nessuna dipendenza nuova.

MULTI-SCHERMO (2026-11): un SOLO processo/server per sessione, tante finestre.
    nxs-horus                    finestra con la vista completa
    nxs-horus --vista cyber      finestra con la vista Cyber (o disastri,
                                 trasporti, geopolitica, minacce)
    nxs-horus --nosala           finestra normale anche se e' scelta la
                                 riapertura automatica della sala operativa
Se HORUS e' gia' aperto, la seconda invocazione NON avvia un altro server:
chiede a quello attivo (POST /api/open-window) di aprire un'altra finestra,
cosi' i dati si scaricano una volta sola anche con 4 monitor. Il pulsante
"nuova finestra" nella pagina usa lo stesso meccanismo. Il processo termina
quando si chiude l'ultima finestra.

Se WebKit non c'e' (o non c'e' display), ripiega aprendo l'URL locale nel
browser di sistema e resta vivo a servire la dashboard.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
import webbrowser

from nxs_horus import server

VISTE = ("completa", "cyber", "disastri", "trasporti", "geopolitica", "minacce")


def _port_file():
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return os.path.join(base, "nxs-horus-%d.port" % os.getuid())


def _running_port():
    """Porta di un HORUS gia' attivo per questo utente (o None)."""
    try:
        port = int(open(_port_file()).read().strip())
        with urllib.request.urlopen("http://127.0.0.1:%d/api/status" % port, timeout=2):
            return port
    except Exception:          # noqa: BLE001 - file assente/stantio/server giu'
        return None


def _ask_window(port, vista):
    """Chiede all'HORUS attivo di aprire una finestra. True se l'ha aperta."""
    req = urllib.request.Request(
        "http://127.0.0.1:%d/api/open-window" % port,
        data=json.dumps({"vista": vista}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return bool(json.loads(r.read().decode()).get("gtk"))
    except Exception:          # noqa: BLE001
        return False


def _url(port, vista):
    u = "http://127.0.0.1:%d/" % port
    return u + ("?vista=" + vista if vista and vista != "completa" else "")


class _Windows:
    """Gestore delle finestre WebKit di questo processo."""

    _TITOLI = {"cyber": "Cyber", "disastri": "Disastri e clima",
               "trasporti": "Spazio e trasporti", "geopolitica": "Geopolitica",
               "minacce": "Minacce"}

    def __init__(self, port):
        import gi
        gi.require_version("Gtk", "3.0")
        try:
            gi.require_version("WebKit2", "4.1")     # Alpine / NexusSec
        except ValueError:
            gi.require_version("WebKit2", "4.0")     # distro con la sola 4.0
        from gi.repository import Gtk, WebKit2, Gdk, GLib
        self.Gtk, self.WebKit2, self.GLib = Gtk, WebKit2, GLib
        self.port = port
        self.count = 0
        # Fondo scuro coerente finche' la pagina non ha caricato.
        css = Gtk.CssProvider()
        css.load_from_data(b"window { background:#050a14; }")
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def open(self, vista="", parete=None, monitor=None):
        Gtk, WebKit2 = self.Gtk, self.WebKit2
        t = self._TITOLI.get(vista)
        if parete:
            t = "Parete"
        win = Gtk.Window(title="HORUS" + (" - " + t if t else " - Occhio OSINT globale"))
        win.set_default_size(1280, 800)
        win.set_icon_name("nxs-horus")
        view = WebKit2.WebView()
        st = view.get_settings()
        # Strumenti di sviluppo (voce "Ispeziona" del tasto destro) solo per il
        # debug: per l'utente portavano a un inspector incomprensibile.
        st.set_property("enable-developer-extras", os.environ.get("NXS_HORUS_DEBUG") == "1")
        view.connect("context-menu", self._menu)
        # La pagina chiede alla finestra nativa di chiudersi (pulsante ✕ della
        # parete): window.close() su una finestra non aperta da script e'
        # ignorato da WebKit, e la parete a tutto schermo non ha bordi.
        ucm = view.get_user_content_manager()
        if ucm.register_script_message_handler("horus"):
            ucm.connect("script-message-received::horus", self._msg, win)
        win._horus_view = view
        # dove torna questa finestra se e' l'ultima e chiede di chiudersi
        win._horus_home = _url(self.port, "" if parete else vista)
        # La pagina riconosce di girare nella finestra nativa (pulsante "nuova
        # finestra" -> /api/open-window invece di window.open).
        st.set_user_agent_with_application_details("NexusSecHORUS", "1")
        win.add(view)
        url = _url(self.port, vista)
        if parete:
            url = "http://127.0.0.1:%d/?parete=%s" % (self.port, parete)
        view.load_uri(url)
        win.connect("destroy", self._closed)
        if monitor is not None and int(monitor) >= 0:
            # Parete della sala operativa: a tutto schermo sul SUO monitor
            g = self._geom(monitor)
            if g:
                win.move(g["x"] + 40, g["y"] + 40)
                win.set_default_size(max(640, g["w"] - 80), max(480, g["h"] - 80))
        win.show_all()
        if monitor is not None and int(monitor) < 0:
            # «Apri qui»: finestra NORMALE (barra del titolo, X, spostabile),
            # solo ingrandita. Il tutto schermo resta per «Avvia» (un monitor
            # per parete, come uno schermo da sala).
            win.maximize()
        elif monitor is not None:
            try:
                win.fullscreen_on_monitor(win.get_screen(), int(monitor))
            except Exception:              # noqa: BLE001 - GTK vecchio: fullscreen semplice
                win.fullscreen()
        self.count += 1
        return False                       # per GLib.idle_add

    def _menu(self, view, menu, event, hit):
        """Tasto destro: solo le voci utili (copia/incolla/seleziona, copia
        collegamento o immagine). Niente Indietro/Ricarica/Ispeziona."""
        if os.environ.get("NXS_HORUS_DEBUG") == "1":
            return False
        A = self.WebKit2.ContextMenuAction
        ok = set()
        for nome in ("COPY", "CUT", "PASTE", "DELETE", "SELECT_ALL", "COPY_LINK_TO_CLIPBOARD",
                     "COPY_IMAGE_TO_CLIPBOARD", "COPY_IMAGE_URL_TO_CLIPBOARD", "INPUT_METHODS", "UNICODE",
                     "SPELLING_GUESS", "NO_GUESSES_FOUND", "IGNORE_SPELLING", "LEARN_SPELLING"):
            if hasattr(A, nome):
                ok.add(getattr(A, nome))
        for it in list(menu.get_items()):
            if it.get_stock_action() not in ok and not it.is_separator():
                menu.remove(it)
        # separatori rimasti in testa/coda o doppi
        its = list(menu.get_items())
        prec = True
        for i, it in enumerate(its):
            if it.is_separator() and (prec or i == len(its) - 1):
                menu.remove(it)
            prec = it.is_separator()
        return menu.get_n_items() == 0       # True = nessun menu

    def _msg(self, ucm, res, win):
        try:
            v = res.get_js_value().to_string()
        except Exception:                    # noqa: BLE001
            return
        if v == "chiudi":
            if self.count > 1:
                win.destroy()                  # solo questa finestra (parete)
            else:
                # ultima finestra: chiuderla spegnerebbe HORUS. Si torna invece
                # a HORUS normale, nella vista da cui era partito.
                win.unfullscreen()
                win.set_title("HORUS - Occhio OSINT globale")
                win._horus_view.load_uri(win._horus_home)

    # ---- schermi (sala operativa) ----
    def _monitors(self):
        from gi.repository import Gdk
        disp = Gdk.Display.get_default()
        out = []
        for i in range(disp.get_n_monitors()):
            m = disp.get_monitor(i)
            g = m.get_geometry()
            out.append({"n": i, "x": g.x, "y": g.y, "w": g.width, "h": g.height,
                        "name": m.get_model() or ("Schermo %d" % (i + 1)),
                        "primary": bool(m.is_primary())})
        return out

    def _geom(self, n):
        for m in self._monitors():
            if m["n"] == int(n):
                return m
        return None

    def screens(self):
        """Dal thread del server: chiede gli schermi al main loop e aspetta."""
        import threading
        box, ev = {}, threading.Event()

        def job():
            try:
                box["v"] = self._monitors()
            finally:
                ev.set()
            return False
        self.GLib.idle_add(job)
        ev.wait(3)
        return box.get("v") or []

    def snapshot(self, url):
        """Schermata dell'INTERA pagina (prove A1), dal thread del server. Vista
        WebKit fuori schermo e con contesto effimero (niente cookie/cache
        condivisi). Se le richieste escono da Tor e non riesco a mettere Tor
        anche qui, NIENTE schermata: non deve mai scoprire l'IP reale."""
        import threading
        box, ev = {}, threading.Event()
        GLib, Gtk, WebKit2 = self.GLib, self.Gtk, self.WebKit2

        def finito(png=None):
            if "fatto" in box:
                return
            box["fatto"] = True
            box["png"] = png
            try:
                box["win"].destroy()
            except Exception:              # noqa: BLE001
                pass
            ev.set()

        def job():
            try:
                from nxs_horus import server as _srv
                tor = _srv._via_prove() == "Tor"
                ctx = WebKit2.WebContext.new_ephemeral()
                if tor:
                    ok = False
                    try:
                        ps = WebKit2.NetworkProxySettings.new("socks5://127.0.0.1:9050", None)
                        try:
                            ctx.get_website_data_manager().set_network_proxy_settings(
                                WebKit2.NetworkProxyMode.CUSTOM, ps)
                        except AttributeError:
                            ctx.set_network_proxy_settings(WebKit2.NetworkProxyMode.CUSTOM, ps)
                        ok = True
                    except Exception:      # noqa: BLE001
                        ok = False
                    if not ok:
                        finito(None)
                        return False
                view = WebKit2.WebView.new_with_context(ctx)
                win = Gtk.OffscreenWindow()
                win.set_default_size(1280, 900)
                win.add(view)
                win.show_all()
                box["win"] = win

                def fatto(v, res):
                    try:
                        surf = v.get_snapshot_finish(res)
                        import io
                        buf = io.BytesIO()
                        surf.write_to_png(buf)
                        finito(buf.getvalue())
                    except Exception:      # noqa: BLE001
                        finito(None)

                def scatta():
                    if "fatto" not in box:
                        view.get_snapshot(WebKit2.SnapshotRegion.FULL_DOCUMENT,
                                          WebKit2.SnapshotOptions.NONE, None, fatto)
                    return False

                def carico(_v, evento):
                    if evento == WebKit2.LoadEvent.FINISHED:
                        GLib.timeout_add(1500, scatta)
                view.connect("load-changed", carico)
                view.load_uri(url)
                GLib.timeout_add(35000, lambda: (finito(None), False)[1])
            except Exception:              # noqa: BLE001
                finito(None)
            return False
        GLib.idle_add(job)
        ev.wait(45)
        return box.get("png")

    def pdf(self, html_path, pdf_path):
        """Stampa in PDF (A4) un file HTML locale, dal thread del server (A3)."""
        import threading
        box, ev = {}, threading.Event()
        GLib, Gtk, WebKit2 = self.GLib, self.Gtk, self.WebKit2

        def fine(ok):
            if "fatto" in box:
                return
            box["fatto"] = ok
            try:
                box["win"].destroy()
            except Exception:              # noqa: BLE001
                pass
            ev.set()

        def job():
            try:
                view = WebKit2.WebView()
                win = Gtk.OffscreenWindow()
                win.set_default_size(900, 1200)
                win.add(view)
                win.show_all()
                box["win"] = win

                def stampa():
                    op = WebKit2.PrintOperation.new(view)
                    ps = Gtk.PrintSettings()
                    # Il nome della stampante virtuale e' TRADOTTO da GTK
                    # ("Stampa su file" in italiano): con quello inglese fallisce.
                    import gettext
                    nome = gettext.translation("gtk30", fallback=True).gettext("Print to File")
                    ps.set_printer(nome)
                    ps.set(Gtk.PRINT_SETTINGS_OUTPUT_FILE_FORMAT, "pdf")
                    ps.set(Gtk.PRINT_SETTINGS_OUTPUT_URI, GLib.filename_to_uri(pdf_path, None))
                    op.set_print_settings(ps)
                    ss = Gtk.PageSetup()
                    ss.set_paper_size(Gtk.PaperSize.new(Gtk.PAPER_NAME_A4))
                    op.set_page_setup(ss)
                    op.connect("finished", lambda *_: GLib.timeout_add(300, lambda: (fine(True), False)[1]))
                    op.connect("failed", lambda *_: fine(False))
                    op.print_()
                    return False

                def carico(_v, evento):
                    if evento == WebKit2.LoadEvent.FINISHED:
                        GLib.timeout_add(600, stampa)
                view.connect("load-changed", carico)
                view.load_uri(GLib.filename_to_uri(html_path, None))
                GLib.timeout_add(40000, lambda: (fine(False), False)[1])
            except Exception:              # noqa: BLE001
                fine(False)
            return False
        GLib.idle_add(job)
        ev.wait(50)
        return bool(box.get("fatto"))

    def walls(self, items):
        """Apre una parete per schermo (dal thread del server)."""
        for it in items:
            self.GLib.idle_add(lambda it=it: self.open("", parete=it["wall"], monitor=it["monitor"]))

    def _closed(self, _w):
        self.count -= 1
        if self.count <= 0:
            self.Gtk.main_quit()

    def request(self, vista):
        """Chiamata dal thread del server: la GUI si tocca solo dal main loop."""
        self.GLib.idle_add(self.open, vista)


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    vista = ""
    if "--vista" in argv:
        i = argv.index("--vista")
        vista = (argv[i + 1] if i + 1 < len(argv) else "").lower()
        if vista not in VISTE:
            sys.stderr.write("vista sconosciuta: %s (usa: %s)\n" % (vista, ", ".join(VISTE)))
            return 2

    # HORUS gia' aperto? Apri solo un'altra finestra sul server esistente.
    if "--serve" not in argv:
        port = _running_port()
        if port:
            if not _ask_window(port, vista):
                # HORUS attivo ma senza finestre native (ripiego su browser):
                # apriamo una scheda sullo STESSO server, niente secondo server.
                webbrowser.open(_url(port, vista))
            return 0

    httpd, port = server.serve_in_thread()

    # Modo "solo server": stampa l'URL e resta in ascolto (utile per debug/test).
    if "--serve" in argv:
        print(_url(port, vista), flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0

    pf = _port_file()
    try:
        with open(pf, "w") as f:
            f.write(str(port))
    except OSError:
        pf = None
    try:
        try:
            wins = _Windows(port)
        except Exception as e:             # noqa: BLE001
            # Nessun WebKit/display: ripiega sul browser di sistema.
            sys.stderr.write("HORUS: WebKit non disponibile (%s); apro nel browser.\n" % e)
            try:
                webbrowser.open(_url(port, vista))
            except Exception:              # noqa: BLE001
                print("HORUS attivo su %s (Ctrl-C per uscire)" % _url(port, vista))
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                pass
            return 0
        server.OPEN_WINDOW = wins.request
        server.OPEN_WALLS = wins.walls
        from nxs_horus import prove as _prove
        _prove.SNAPSHOT = wins.snapshot
        server.PDF = wins.pdf
        from nxs_horus import sala
        sala.SCREENS = wins.screens
        # Disposizione della sala da riaprire all'avvio (se scelta dall'utente)
        auto = None if (vista or "--nosala" in argv) else sala.autostart_items()
        if auto:
            mons = {m["n"] for m in wins._monitors()}
            auto = [it for it in auto if it["monitor"] in mons and it["wall"] in sala._load()["walls"]]
        if auto:
            for it in auto:
                wins.open("", parete=it["wall"], monitor=it["monitor"])
        else:
            wins.open(vista)
        wins.Gtk.main()
    finally:
        if pf:
            try:
                if open(pf).read().strip() == str(port):
                    os.remove(pf)
            except OSError:
                pass
    return 0

