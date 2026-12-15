# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Centro di Controllo NexusSec OS.

Stile MATE Control Center: finestra unica con sezioni e tiles. Ogni tile
apre una vera interfaccia grafica nativa (vedi nxs_cc/views.py), non un
terminale ne un dump testuale.
"""
from __future__ import annotations

import subprocess
import sys
import traceback

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from nxs_cc.common import (apply_css, info_dialog, install_screens_refresh_monitor,
                           center_toplevel_windows, cc_tile, cc_style)
from nxs_cc import views

try:
    from nxs_i18n import t as _t          # traduzioni (it/en/fr/es/de)
except Exception:                         # noqa: BLE001
    def _t(key, **kw):                    # fallback: non rompe mai la UI
        return key


def launch(view: str):
    """Apre una vista come PROCESSO separato (nxs-control-center <view>).

    Cosi' la finestra principale resta una sola toplevel (su Xfbdev aprire
    piu' toplevel nello stesso processo si e' rivelato instabile) e un
    eventuale crash della vista non porta giu' il Centro di Controllo.
    """
    def handler(_btn=None):
        try:
            subprocess.Popen(["nxs-control-center", view])
        except Exception:                # noqa: BLE001
            traceback.print_exc()
            # fallback in-process se il launcher non e' nel PATH
            fn = VIEW_MAP.get(view)
            if fn:
                fn()
    return handler


def launch_app(argv):
    """Handler che avvia un'applicazione esterna (processo separato)."""
    def handler(_btn=None):
        try:
            subprocess.Popen(argv)
        except Exception:                # noqa: BLE001
            traceback.print_exc()
    return handler


def safe(handler):
    """Avvolge un handler di tile: un'eccezione mostra un dialog e viene
    loggata (su /tmp/nxs-cc.log via stderr) invece di chiudere tutto.
    Logga inizio/fine dell'handler con flush, cosi' un crash NATIVO (che
    salta il try/except) lascia comunque traccia nel log."""
    name = getattr(handler, "__name__", str(handler))
    def wrapper(*args, **kwargs):
        print("[cc] >>> apertura: %s" % name, flush=True)
        try:
            r = handler(*args, **kwargs)
            print("[cc] <<< completato: %s" % name, flush=True)
            return r
        except Exception as e:           # noqa: BLE001
            traceback.print_exc()
            try:
                info_dialog(_t("v.error"), "%s: %s" % (type(e).__name__, e),
                            level="error")
            except Exception:
                pass
        return None
    return wrapper

# NB: NIENTE stringhe tradotte a livello di modulo. Il demone "caldo"
# (nxs_cc.launcherd) importa questo modulo UNA volta: una costante legata qui
# resterebbe nella lingua del boot. Le stringhe si risolvono con _t() al momento
# di costruire la finestra (vedi build_window), cosi' seguono la lingua attiva.

# Viste apribili direttamente da riga di comando (usate dal menu Openbox
# per saltare al pannello giusto senza passare da un terminale):
#   nxs-control-center pacchetti
def _apri_casi(_btn=None):
    """Apre la gestione dei casi forensi (import pigro, come per i dischi)."""
    from nxs_case.view import open_case
    return open_case()


def _apri_presidio(_btn=None):
    """Apre il Presidio NIS2 (import pigro come per casi e dischi)."""
    from nxs_presidio.view import open_presidio
    return open_presidio()


def _apri_dischi(_btn=None):
    """Apre il gestore dischi. Import pigro: nxs_disks vive in un modulo suo
    (riusabile in Vesper) e il Centro di Controllo deve partire anche senza."""
    from nxs_disks.view import open_disks
    return open_disks()


VIEW_MAP = {
    "sysinfo": views.open_sysinfo,
    "monitor": views.open_monitor,
    "rete": views.open_network,
    "network": views.open_network,
    "pacchetti": views.open_packages,
    "packages": views.open_packages,
    "log": views.open_logs,
    "logs": views.open_logs,
    "hotkey": views.open_hotkeys,
    "barra": views.open_statusbar,
    "pannello": views.open_statusbar,
    "statusbar": views.open_statusbar,
    "panel": views.open_statusbar,
    "temi-finestre": views.open_openbox_theme,
    "openbox-theme": views.open_openbox_theme,
    "aspetto-coordinato": views.open_appearance,
    "appearance": views.open_appearance,
    "menu": views.open_menu_editor,
    "tema-gtk": views.open_gtk_theme,
    "tastiera": views.open_keyboard,
    "sfondo": views.open_wallpaper,
    "salvaschermo": views.open_screensaver,
    "screensaver": views.open_screensaver,
    "autostart": views.open_autostart,
    "bluetooth": views.open_bluetooth,
    "stile-finestre": views.open_window_style,
    "window-style": views.open_window_style,
    "sicurezza": views.open_security,
    "security": views.open_security,
    "firewall": views.open_firewall,
    "aggiornamenti": views.open_updates,
    "updates": views.open_updates,
    "utenti": views.open_users,
    "users": views.open_users,
    "schermi": views.open_screens,
    "screens": views.open_screens,
    "dischi": _apri_dischi,
    "disks": _apri_dischi,
    "casi": _apri_casi,
    "case": _apri_casi,
    "presidio": _apri_presidio,
    "nis2": _apri_presidio,
    "mouse": views.open_mouse,
    "touchpad": views.open_mouse,
    "ia": views.open_ai,
    "ai": views.open_ai,
    "assistente": lambda *_a: __import__("nxs_cc.ia_view", fromlist=["x"]).open_assistente(),
    "lingua": views.open_language,
    "aspetto": views.open_look,
    "look": views.open_look,
    "language": views.open_language,
    "pratiche": lambda *_a: __import__("nxs_pratiche.view", fromlist=["x"]).open_pratiche(),
    "pratica": lambda *_a: __import__("nxs_pratiche.view", fromlist=["x"]).open_pratiche(),
    "perimetro": lambda *_a: __import__("nxs_cc.perimetro_view", fromlist=["x"]).open_perimetro(),
    "relazione": lambda *_a: __import__("nxs_cc.relazione_view", fromlist=["x"]).open_relazione(),
    "report": lambda *_a: __import__("nxs_cc.relazione_view", fromlist=["x"]).open_relazione(),
    "scope": lambda *_a: __import__("nxs_cc.perimetro_view", fromlist=["x"]).open_perimetro(),
    "purple": lambda *_a: __import__("nxs_cc.purple_view", fromlist=["x"]).open_purple(),
    "purpleteam": lambda *_a: __import__("nxs_cc.purple_view", fromlist=["x"]).open_purple(),
    "canali": lambda *_a: __import__("nxs_cc.horus_canali", fromlist=["x"]).open_horus_canali(),
    "horus-canali": lambda *_a: __import__("nxs_cc.horus_canali", fromlist=["x"]).open_horus_canali(),
}


def Tile(icon_name: str, label: str, tooltip: str, handler, keywords: str = ""):
    """Tessera (2026-12-05): icona simbolica + titolo + una riga di descrizione."""
    return cc_tile(icon_name, label, tooltip, safe(handler), keywords)


def section(title: str, tiles: list) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    lab = Gtk.Label(label=title.upper() if cc_style() == "sobrio" else title)
    lab.set_xalign(0)
    lab.get_style_context().add_class("nxs-section")
    box.pack_start(lab, False, False, 0)
    flow = Gtk.FlowBox()
    flow.set_selection_mode(Gtk.SelectionMode.NONE)
    flow.set_max_children_per_line(3)
    flow.set_min_children_per_line(1)
    flow.set_homogeneous(True)
    flow.set_column_spacing(8)
    flow.set_row_spacing(8)
    for t in tiles:
        flow.add(t)
    box.pack_start(flow, False, False, 0)
    box.nxs_flow = flow
    box.nxs_tiles = tiles
    return box


def _aspetto_voci():
    """Voci raccolte sotto "Aspetto" (anche per la ricerca dalla finestra
    principale): (vista, icona, chiave titolo, chiave descrizione)."""
    return [("aspetto-coordinato", "preferences-color-symbolic", "cc.t.coord", "cc.d.coord"),
            ("tema-gtk", "applications-graphics-symbolic", "cc.t.gtktheme", "cc.d.gtktheme"),
            ("stile-finestre", "view-grid-symbolic", "cc.t.windowstyle", "cc.d.windowstyle"),
            ("temi-finestre", "preferences-system-symbolic", "cc.t.obtheme", "cc.d.obtheme"),
            ("sfondo", "preferences-desktop-wallpaper-symbolic", "cc.t.wallpaper", "cc.d.wallpaper"),
            ("pannello", "preferences-desktop-display-symbolic", "cc.t.panel", "cc.d.panel"),
            ("menu", "text-x-generic-symbolic", "cc.t.menu", "cc.d.menu")]


def build_window() -> Gtk.Window:
    apply_css()
    app_title = _t("cc.app_title")
    win = Gtk.Window(title=app_title)
    win.set_default_size(900, 640)
    win.set_position(Gtk.WindowPosition.CENTER)
    win.get_style_context().add_class("nxs-sobrio")
    win.connect("destroy", Gtk.main_quit)

    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    win.add(outer)

    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    header.get_style_context().add_class("nxs-headerbar")
    tb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    title = Gtk.Label(label=app_title); title.set_xalign(0)
    title.get_style_context().add_class("title")
    sub = Gtk.Label(label=_t("cc.subtitle")); sub.set_xalign(0)
    sub.get_style_context().add_class("subtitle")
    tb.pack_start(title, False, False, 0)
    tb.pack_start(sub, False, False, 0)
    header.pack_start(tb, True, True, 0)
    cerca = Gtk.SearchEntry()
    cerca.set_placeholder_text(_t("cc.search"))
    cerca.set_size_request(260, -1)
    cerca.set_valign(Gtk.Align.CENTER)
    header.pack_end(cerca, False, False, 0)
    outer.pack_start(header, False, False, 0)

    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    outer.pack_start(sw, True, True, 0)

    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    body.set_margin_top(12); body.set_margin_bottom(14)
    body.set_margin_start(18); body.set_margin_end(18)
    sw.add(body)

    def T(icon, chiave, vista_o_handler, keywords=""):
        h = launch(vista_o_handler) if isinstance(vista_o_handler, str) else vista_o_handler
        return Tile(icon, _t("cc.t." + chiave), _t("cc.d." + chiave), h, keywords)

    parole_aspetto = " ".join(_t(tk) + " " + _t(dk) for _v, _i, tk, dk in _aspetto_voci())
    sezioni = [
        (_t("cc.sec.look"), [
            T("applications-system-symbolic", "profile", launch_app(["nxs-profile"])),
            T("preferences-color-symbolic", "appearance", "aspetto", parole_aspetto),
            T("preferences-desktop-locale-symbolic", "language", "lingua"),
            T("preferences-desktop-screensaver-symbolic", "screensaver", "salvaschermo"),
        ]),
        (_t("cc.sec.system"), [
            T("software-update-available-symbolic", "updates", "aggiornamenti"),
            T("power-profile-performance-symbolic", "monitor", "monitor"),
            T("package-x-generic-symbolic", "packages", "pacchetti"),
            T("document-open-recent-symbolic", "logs", "log"),
            T("applications-science-symbolic", "ai", "ia"),
            T("computer-symbolic", "sysinfo", "sysinfo"),
        ]),
        (_t("cc.sec.devices"), [
            T("network-wireless-symbolic", "network", "rete"),
            T("bluetooth-active-symbolic", "bluetooth", "bluetooth"),
            T("video-display-symbolic", "screens", "schermi"),
            T("drive-harddisk-symbolic", "disks", "dischi"),
            T("input-keyboard-symbolic", "keyboard", "tastiera"),
            T("input-mouse-symbolic", "mouse", "mouse"),
        ]),
        (_t("cc.sec.secpriv"), [
            T("security-high-symbolic", "security", "sicurezza", "tor anonimato panico wipe mac"),
            T("network-transmit-receive-symbolic", "firewall", "firewall"),
            T("system-users-symbolic", "users", "utenti"),
            T("network-server-symbolic", "horuscanali", "canali", "horus chiavi api osint fonti pagamento misp opencti"),
        ]),
        (_t("cc.sec.tools"), [
            T("preferences-desktop-keyboard-shortcuts-symbolic", "hotkeys", "hotkey"),
            T("system-run-symbolic", "autostart", "autostart"),
            T("x-office-address-book-symbolic", "pratiche", "pratiche", "pratica commessa cliente incarico perimetro scope relazione report registro pentest red blue forense nis2"),
            T("folder-documents-symbolic", "cases", "casi"),
            T("security-high-symbolic", "presidio", "presidio", "nis2 acn csirt gdpr garante perimetro conformita incidente"),
            T("emblem-system-symbolic", "purple", "purple", "attacco difesa rilevamento sigma suricata red blue soc ATT&CK copertura hayabusa"),
        ]),
    ]
    blocchi = []
    for titolo, tiles in sezioni:
        b = section(titolo, tiles)
        body.pack_start(b, False, False, 0)
        blocchi.append(b)
    vuoto = Gtk.Label(label=_t("cc.noresult"))
    vuoto.get_style_context().add_class("nxs-val")
    vuoto.set_no_show_all(True)
    body.pack_start(vuoto, False, False, 20)

    def filtra(_e=None):
        q = cerca.get_text().strip().lower()
        trovate = 0
        for b in blocchi:
            n = 0
            for t in b.nxs_tiles:
                ok = not q or all(p in t.nxs_cerca for p in q.split())
                t.get_parent().set_visible(ok)        # il FlowBoxChild
                n += ok
            b.set_visible(n > 0)
            trovate += n
        vuoto.set_visible(trovate == 0)
    cerca.connect("search-changed", filtra)

    def invio(_e):
        # Invio apre la prima voce trovata
        for b in blocchi:
            for t in b.nxs_tiles:
                if t.get_parent().get_visible():
                    t.clicked()
                    return
    cerca.connect("activate", invio)

    footer = Gtk.Label(label=_t("cc.footer"))
    footer.set_xalign(0)
    footer.get_style_context().add_class("nxs-footer")
    outer.pack_start(footer, False, False, 0)

    win.connect("show", lambda *_: cerca.grab_focus())
    return win


def run() -> int:
    apply_css()
    args = sys.argv[1:]
    try:
        if args and args[0] in VIEW_MAP:
            # Apre solo la vista richiesta (modalita' standalone da menu).
            VIEW_MAP[args[0]]()
            for w in Gtk.Window.list_toplevels():
                if w.get_visible():
                    w.connect("destroy", Gtk.main_quit)
        else:
            win = build_window()
            win.show_all()
    except Exception:                    # noqa: BLE001
        traceback.print_exc()
        info_dialog(_t("cc.start_error"),
                    _t("cc.start_error_body"), level="error")
        return 1
    # Dopo un cambio schermi (nxs-screens) la finestra si ricentra sul monitor
    # attivo da sola, senza chiudere e riaprire.
    install_screens_refresh_monitor(center_toplevel_windows)
    Gtk.main()
    return 0
