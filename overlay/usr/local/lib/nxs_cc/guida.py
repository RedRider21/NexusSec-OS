# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Guide offline degli strumenti (pulsante «?» delle finestre).

Pagine statiche in /usr/local/share/nexussec/guide/<app>/<lingua>/index.html
(generate da build/make-guide-strumenti.py). Si aprono nel browser di NexusSec
alla sezione giusta (#ancora); lingua = lingua attiva, ripiego en poi it.
"""
import os
import shutil
import subprocess
import webbrowser
from pathlib import Path

RADICE = os.environ.get("NXS_GUIDE_DIR") or "/usr/local/share/nexussec/guide"
MANUALE = os.environ.get("NXS_MANUALE") or "/usr/local/share/nexussec/manuale/manuale.html"


def _lingua():
    try:
        from nxs_i18n import current_lang
        return current_lang()
    except Exception:
        return "it"


def percorso(app, lingua=None):
    """File della guida di <app> nella lingua chiesta (o nel ripiego)."""
    for l in (lingua or _lingua(), "en", "it"):
        p = Path(RADICE) / app / l / "index.html"
        if p.is_file():
            return p
    return None


def _apri_url(url):
    if shutil.which("nxs-browser"):
        try:
            subprocess.Popen(["nxs-browser", url], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return True
        except OSError:
            pass
    try:
        return webbrowser.open(url)
    except Exception:
        return False


def apri(app, ancora=None):
    """Apre la guida di <app> alla sezione <ancora>. False se manca."""
    p = percorso(app)
    if p is None:
        return False
    url = p.resolve().as_uri() + ("#" + ancora if ancora else "")
    return _apri_url(url)


def apri_manuale():
    """Copia offline del manuale completo (lo stesso del sito)."""
    if not os.path.isfile(MANUALE):
        return False
    return _apri_url(Path(MANUALE).resolve().as_uri())


def pulsante(win, app, ancora_fn=None):
    """Mette il pulsante «?» a destra nella testata di una panel_window.
    ancora_fn() -> ancora della sezione da aprire (es. dalla scheda in uso)."""
    from gi.repository import Gtk
    try:
        from nxs_i18n import t
        suggerimento = t("cc.guide_tip")
    except Exception:
        suggerimento = "Guida"
    if suggerimento == "cc.guide_tip":
        suggerimento = "Guida"
    b = Gtk.Button(label="?")
    b.set_relief(Gtk.ReliefStyle.NONE)
    b.set_tooltip_text(suggerimento)
    b.get_style_context().add_class("nxs-guida")
    b.connect("clicked", lambda *_: apri(app, ancora_fn() if ancora_fn else None))
    testata = getattr(win, "nxs_header_label", None)
    testata = testata.get_parent() if testata is not None else None
    if testata is not None:
        testata.pack_end(b, False, False, 0)
        b.show()
    return b
