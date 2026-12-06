# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Centro di Controllo -> "Canali dati di HORUS" (punto A4, 2026-12).

Le fonti di HORUS divise in quattro gruppi ben separati:
  1. gratuite, senza chiave (sempre attive)
  2. gratuite con chiave personale (basta registrarsi)
  3. A PAGAMENTO: riquadro a parte, colore diverso, SPENTE DI SERIE; ognuno
     decide se attivarle (chiave + interruttore). HORUS funziona anche senza.
  4. piattaforme della propria organizzazione (MISP, OpenCTI, TAXII)

Il catalogo e l'archivio delle chiavi sono in nxs_horus/fonti.py (lo stesso
che usa HORUS): qui solo l'interfaccia GTK3.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import threading

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib  # noqa: E402

from nxs_cc.common import panel_window   # noqa: E402


def _lingua():
    try:
        from nxs_i18n import current_lang
        return current_lang()
    except Exception:                         # noqa: BLE001
        return "it"

try:
    from nxs_i18n import t as _t
except Exception:                          # noqa: BLE001
    def _t(key, **kw):
        return key

if "/usr/local/lib" not in sys.path:
    sys.path.insert(0, "/usr/local/lib")

_CSS = b"""
.nxs-pay { background-color: #1a1405; border: 1px solid #6b5212; border-radius: 8px; }
.nxs-pay-banner { background-color: #2a2008; border: 1px solid #6b5212; border-radius: 6px; padding: 8px; }
.nxs-pay-banner label, label.nxs-pay-t { color: #ffd27a; }
label.nxs-ok { color: #2ec27e; }
label.nxs-ko { color: #ff5a8a; }
label.nxs-dim { color: #7d8b99; }
"""


def _css():
    p = Gtk.CssProvider()
    try:
        p.load_from_data(_CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 8)
    except Exception:                      # noqa: BLE001 - mai far cadere il CC per lo stile
        pass


def _apri_link(url):
    for exe in ("nxs-browser", "xdg-open"):
        if shutil.which(exe):
            subprocess.Popen([exe, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            return


def _lab(testo, cls=None, wrap=True, xalign=0.0):
    lab = Gtk.Label(label=testo)
    lab.set_xalign(xalign)
    lab.set_line_wrap(wrap)
    if cls:
        lab.get_style_context().add_class(cls)
    return lab


def open_horus_canali(_btn=None):
    from nxs_horus import fonti
    _css()
    win, body = panel_window(_t("v.hc.title"), 780, 760)
    body.pack_start(_lab(_t("v.hc.intro"), "nxs-val"), False, False, 0)

    gruppi = [
        ("libero", _t("v.hc.g.libero"), _t("v.hc.g.libero.d")),
        ("chiave", _t("v.hc.g.chiave"), _t("v.hc.g.chiave.d")),
        ("pagamento", _t("v.hc.g.pagamento"), _t("v.hc.g.pagamento.d")),
        ("organizzazione", _t("v.hc.g.org"), _t("v.hc.g.org.d")),
    ]
    canali = fonti.elenco(_lingua())

    for gid, titolo, desc in gruppi:
        sec = _lab(titolo.upper(), "nxs-section")
        sec.set_margin_top(10)
        body.pack_start(sec, False, False, 0)
        if gid == "pagamento":
            ban = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            ban.get_style_context().add_class("nxs-pay-banner")
            ban.pack_start(_lab(desc), False, False, 0)
            body.pack_start(ban, False, False, 0)
        else:
            body.pack_start(_lab(desc, "nxs-dim"), False, False, 0)
        for c in [x for x in canali if x["gruppo"] == gid]:
            body.pack_start(_riga(c, fonti), False, False, 0)

    win.show_all()
    return win


def _riga(c, fonti):
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    card.get_style_context().add_class("nxs-card")
    if c["gruppo"] == "pagamento":
        card.get_style_context().add_class("nxs-pay")
    top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    nome = _lab(c["nome"], "nxs-key", wrap=False)
    if c["gruppo"] == "pagamento":
        nome.get_style_context().add_class("nxs-pay-t")
    info.pack_start(nome, False, False, 0)
    info.pack_start(_lab(c["cosa"], "nxs-val"), False, False, 0)
    if c.get("limite"):
        info.pack_start(_lab(c["limite"], "nxs-dim"), False, False, 0)
    top.pack_start(info, True, True, 0)

    stato = _lab("", wrap=False, xalign=1.0)
    stato.set_valign(Gtk.Align.CENTER)

    def aggiorna_stato():
        x = next((y for y in fonti.elenco(_lingua()) if y["id"] == c["id"]), c)
        ctx = stato.get_style_context()
        for k in ("nxs-ok", "nxs-ko", "nxs-dim"):
            ctx.remove_class(k)
        if c["gruppo"] == "libero":
            stato.set_text(_t("v.hc.sempre")); ctx.add_class("nxs-ok")
        elif x["attivo"]:
            stato.set_text(_t("v.hc.attiva")); ctx.add_class("nxs-ok")
        elif x["impostata"]:
            stato.set_text(_t("v.hc.spenta")); ctx.add_class("nxs-dim")
        else:
            stato.set_text(_t("v.hc.manca")); ctx.add_class("nxs-dim")
        return x
    top.pack_start(stato, False, False, 0)

    sw = None
    if c["gruppo"] != "libero":
        sw = Gtk.Switch()
        sw.set_valign(Gtk.Align.CENTER)
        sw.set_active(bool(c.get("interruttore")))
        sw.set_tooltip_text(_t("v.hc.sw.pay") if c["gruppo"] == "pagamento" else _t("v.hc.sw"))

        def cambia(s, _p):
            fonti.imposta_attivo(c["id"], s.get_active())
            aggiorna_stato()
        sw.connect("notify::active", cambia)
        top.pack_start(sw, False, False, 0)
    card.pack_start(top, False, False, 0)

    if c.get("come"):
        passi = "\n".join("%d. %s" % (i + 1, p) for i, p in enumerate(c["come"]))
        card.pack_start(_lab(passi, "nxs-dim"), False, False, 0)

    esito = _lab("", "nxs-dim")
    if c.get("accesso"):
        # ACLED: email + password usate UNA volta per avere il permesso (OAuth);
        # la password non si salva mai.
        grid = Gtk.Grid(column_spacing=8, row_spacing=4)
        e_mail, e_pw = Gtk.Entry(), Gtk.Entry()
        e_mail.set_hexpand(True)
        e_mail.set_placeholder_text("nome@esempio.it")
        e_pw.set_visibility(False)
        grid.attach(_lab(_t("v.hc.f.email"), "nxs-dim", wrap=False), 0, 0, 1, 1)
        grid.attach(e_mail, 1, 0, 1, 1)
        grid.attach(_lab(_t("v.hc.f.password"), "nxs-dim", wrap=False), 0, 1, 1, 1)
        grid.attach(e_pw, 1, 1, 1, 1)
        card.pack_start(grid, False, False, 0)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        b_acc, b_ver, b_esci = (Gtk.Button(label=_t("v.hc.accedi")), Gtk.Button(label=_t("v.hc.verifica")),
                                Gtk.Button(label=_t("v.hc.esci")))
        for b in (b_acc, b_ver, b_esci):
            row.pack_start(b, False, False, 0)
        card.pack_start(row, False, False, 0)

        def accedi(_b):
            em, pw = e_mail.get_text(), e_pw.get_text()
            e_pw.set_text("")
            esito.set_text(_t("v.hc.verifico"))

            def job():
                r = fonti.acled_accedi(em, pw)
                GLib.idle_add(lambda: (esito.set_text(("✔ " if r["ok"] else "✖ ") + r["msg"]), aggiorna_stato(), False)[2])
            threading.Thread(target=job, daemon=True).start()

        def ver(_b):
            esito.set_text(_t("v.hc.verifico"))

            def job():
                try:
                    from nxs_horus import server as srv
                    r = fonti.verifica(c["id"], srv._fetch)
                except Exception as e:     # noqa: BLE001
                    r = {"ok": False, "msg": str(e)}
                GLib.idle_add(lambda: (esito.set_text(("✔ " if r.get("ok") else "✖ ") + r.get("msg", "")), False)[1])
            threading.Thread(target=job, daemon=True).start()

        def esci(_b):
            fonti.salva_chiave(c["id"], "")
            esito.set_text(_t("v.hc.tolta"))
            aggiorna_stato()
        b_acc.connect("clicked", accedi)
        e_pw.connect("activate", accedi)
        b_ver.connect("clicked", ver)
        b_esci.connect("clicked", esci)
    elif c["gruppo"] in ("chiave", "pagamento"):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        ent = Gtk.Entry()
        ent.set_visibility(False)
        ent.set_placeholder_text(_t("v.hc.gia") if c["impostata"] else _t("v.hc.incolla"))
        row.pack_start(ent, True, True, 0)
        b_salva = Gtk.Button(label=_t("v.hc.salva"))
        b_ver = Gtk.Button(label=_t("v.hc.verifica"))
        b_tog = Gtk.Button(label=_t("v.hc.rimuovi"))
        for b in (b_salva, b_ver, b_tog):
            row.pack_start(b, False, False, 0)

        def salva(_b):
            v = ent.get_text().strip()
            if not v:
                return
            fonti.salva_chiave(c["id"], v)
            ent.set_text("")
            ent.set_placeholder_text(_t("v.hc.gia"))
            esito.set_text(_t("v.hc.salvata") + (" " + _t("v.hc.ricorda.sw") if c["gruppo"] == "pagamento" else ""))
            aggiorna_stato()

        def togli(_b):
            fonti.salva_chiave(c["id"], "")
            ent.set_placeholder_text(_t("v.hc.incolla"))
            esito.set_text(_t("v.hc.tolta"))
            aggiorna_stato()

        def verifica(_b):
            if ent.get_text().strip():
                salva(None)
            esito.set_text(_t("v.hc.verifico"))

            def job():
                try:
                    from nxs_horus import server as srv
                    r = fonti.verifica(c["id"], srv._fetch)
                except Exception as e:     # noqa: BLE001
                    r = {"ok": False, "msg": str(e)}
                GLib.idle_add(lambda: (esito.set_text(("✔ " if r.get("ok") else ("✖ " if r.get("ok") is False else "")) + r.get("msg", "")), False)[1])
            threading.Thread(target=job, daemon=True).start()
        b_salva.connect("clicked", salva)
        b_tog.connect("clicked", togli)
        b_ver.connect("clicked", verifica)
        ent.connect("activate", salva)
        card.pack_start(row, False, False, 0)

    if c["gruppo"] == "organizzazione":
        cur = fonti.org(c["id"])
        grid = Gtk.Grid(column_spacing=8, row_spacing=4)
        campi = {}
        for i, k in enumerate(c.get("campi", [])):
            grid.attach(_lab(_t("v.hc.f." + k), "nxs-dim", wrap=False), 0, i, 1, 1)
            e = Gtk.Entry()
            e.set_hexpand(True)
            if k in ("key", "token", "password"):
                e.set_visibility(False)
                e.set_placeholder_text(_t("v.hc.gia") if cur.get(k) else "")
            else:
                e.set_text(cur.get(k, ""))
                if k == "url":
                    e.set_placeholder_text("https://…")
            grid.attach(e, 1, i, 1, 1)
            campi[k] = e
        tls = None
        if c["id"] == "misp":
            tls = Gtk.CheckButton(label=_t("v.hc.tls"))
            tls.set_active(cur.get("verify_tls", True))
            grid.attach(tls, 1, len(campi), 1, 1)
        card.pack_start(grid, False, False, 0)
        b = Gtk.Button(label=_t("v.hc.salva"))
        b.set_halign(Gtk.Align.START)

        def salva_org(_b):
            vals = dict(cur)
            for k, e in campi.items():
                t = e.get_text().strip()
                if t or k == "url":
                    vals[k] = t
            if tls is not None:
                vals["verify_tls"] = tls.get_active()
            ok = fonti.salva_org(c["id"], vals)
            esito.set_text(_t("v.hc.salvata") if ok else _t("v.hc.url.ko"))
            aggiorna_stato()
        b.connect("clicked", salva_org)
        card.pack_start(b, False, False, 0)

    if c.get("link"):
        lk = Gtk.Button(label=_t("v.hc.come") if c["gruppo"] != "organizzazione" else _t("v.hc.sito"))
        lk.set_relief(Gtk.ReliefStyle.NONE)
        lk.set_halign(Gtk.Align.START)
        lk.connect("clicked", lambda _b: _apri_link(c["link"]))
        card.pack_start(lk, False, False, 0)
    card.pack_start(esito, False, False, 0)
    aggiorna_stato()
    return card
