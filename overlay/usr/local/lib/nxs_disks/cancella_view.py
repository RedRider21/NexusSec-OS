# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Gestione dischi -> Cancellazione certificata (finestra GTK3).

La logica sta in cancella.py; il lavoro distruttivo lo fa SOLO l'aiuto da root
`nxs-cancella-disco` (lanciato con doas: chiede la password se il sistema e'
irrobustito), che ripete tutti i controlli. Qui si sceglie il disco, si scrive
il numero di serie come conferma e alla fine si scrive l'attestato.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Pango  # noqa: E402

from nxs_cc.common import panel_window, icon_button, run_bg
from nxs_disks import cancella as C
from nxs_disks import model

try:
    from nxs_i18n import t as _t
except Exception:                # noqa: BLE001
    def _t(key, **kw):
        return key

TIPI = {"hdd": "HDD", "ssd": "SSD", "nvme": "NVMe", "usb": "USB", "sd": "SD"}
VERIFICHE = (1, 10, 100)


def _etichetta(testo, cls=None):
    lab = Gtk.Label(label=testo)
    lab.set_xalign(0)
    lab.set_line_wrap(True)
    if cls:
        lab.get_style_context().add_class(cls)
    return lab


def _apri(percorso):
    run_bg(["nxs-browser", "file://" + percorso])


def open_cancella(_btn=None, parent=None):
    win, body = panel_window(_t("dk.wipe.title"), 860, 700)
    if parent is not None:
        win.set_transient_for(parent)
    body.pack_start(_etichetta(_t("dk.wipe.intro"), "nxs-val"), False, False, 0)

    # colonne: path, disco, modello+serie, tipo, metodo consigliato
    store = Gtk.ListStore(str, str, str, str, str)
    tree = Gtk.TreeView(model=store)
    for titolo, col in ((_t("dk.wipe.col_disk"), 1), (_t("dk.wipe.col_model"), 2),
                        (_t("dk.wipe.col_type"), 3), (_t("dk.wipe.col_method"), 4)):
        r = Gtk.CellRendererText()
        r.set_property("ellipsize", Pango.EllipsizeMode.END)
        c = Gtk.TreeViewColumn(titolo, r, text=col)
        c.set_resizable(True)
        c.set_expand(col in (2, 4))
        if col == 1:
            c.set_min_width(120)
        tree.append_column(c)
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    sc.set_size_request(-1, 130)
    sc.add(tree)
    body.pack_start(sc, False, True, 0)

    nascosti = _etichetta(_t("dk.wipe.hidden"))
    nascosti.set_markup("<b>%s</b>" % GLib.markup_escape_text(_t("dk.wipe.hidden")))
    body.pack_start(nascosti, False, False, 0)
    esclusi = _etichetta("", "nxs-val")
    body.pack_start(esclusi, False, False, 0)

    griglia = Gtk.Grid(column_spacing=12, row_spacing=8)
    body.pack_start(griglia, False, False, 0)

    def riga(n, chiave, widget):
        lab = Gtk.Label(label=_t(chiave))
        lab.set_xalign(0)
        griglia.attach(lab, 0, n, 1, 1)
        widget.set_hexpand(True)
        griglia.attach(widget, 1, n, 1, 1)

    c_metodo = Gtk.ComboBoxText()
    riga(0, "dk.wipe.method", c_metodo)
    l_livello = _etichetta("-")
    riga(1, "dk.wipe.level", l_livello)
    c_verifica = Gtk.ComboBoxText()
    for p in VERIFICHE:
        c_verifica.append(str(p), _t("dk.wipe.chk_v", p=p))
    c_verifica.set_active(0)
    riga(2, "dk.wipe.check", c_verifica)
    e_op = Gtk.Entry(placeholder_text=_t("dk.wipe.ph_op"))
    riga(3, "dk.wipe.operator", e_op)
    e_rif = Gtk.Entry(placeholder_text=_t("dk.wipe.ph_ref"))
    riga(4, "dk.wipe.ref", e_rif)

    nota = _etichetta("", "nxs-val")
    body.pack_start(nota, False, False, 0)
    pacchetto = Gtk.Box(spacing=8)
    l_pac = _etichetta("")
    b_pac = Gtk.Button()
    pacchetto.pack_start(l_pac, True, True, 0)
    pacchetto.pack_start(b_pac, False, False, 0)
    pacchetto.set_no_show_all(True)
    body.pack_start(pacchetto, False, False, 0)

    # riquadro "operazione irreversibile"
    cornice = Gtk.Frame()
    rq = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    for m in ("top", "bottom", "start", "end"):
        getattr(rq, "set_margin_" + m)(10)
    l_irr = _etichetta("")
    e_ser = Gtk.Entry(placeholder_text=_t("dk.wipe.ph_serial"))
    rq.pack_start(l_irr, False, False, 0)
    rq.pack_start(e_ser, False, False, 0)
    cornice.add(rq)
    body.pack_start(cornice, False, False, 0)

    avanz = Gtk.ProgressBar(show_text=True)
    avanz.set_no_show_all(True)
    body.pack_start(avanz, False, False, 0)
    stato = _etichetta("", "nxs-val")
    stato.set_selectable(True)
    body.pack_start(stato, False, False, 0)

    pulsanti = Gtk.Box(spacing=6)
    b_go = icon_button(_t("dk.wipe.go"), "edit-delete-symbolic", primary=True)
    b_prec = icon_button(_t("dk.wipe.prev"), "document-open-symbolic")
    b_agg = icon_button(_t("v.refresh"), "view-refresh-symbolic")
    b_att = icon_button(_t("dk.wipe.open"), "x-office-document-symbolic")
    b_att.set_no_show_all(True)
    for b in (b_go, b_prec, b_agg, b_att):
        pulsanti.pack_start(b, False, False, 0)
    body.pack_start(pulsanti, False, False, 0)

    ctx = {"dischi": [], "sel": None, "busy": False, "proc": None, "attestato": ""}

    def disco_sel():
        m, it = tree.get_selection().get_selected()
        if it is None:
            return None
        p = m[it][0]
        return next((d for d in ctx["dischi"] if d["path"] == p), None)

    def ricarica(_w=None):
        if ctx["busy"]:
            return
        store.clear()
        tutti = C.candidati(tutti=True)
        ctx["dischi"] = [d for d in tutti if not d["escluso"]]
        for d in ctx["dischi"]:
            store.append([d["path"], "%s · %s" % (d["nome"], model.human(d["byte"])),
                          "%s · S/N %s" % (d["modello"] or "-", d["seriale"] or "-"),
                          TIPI.get(d["tipo"], d["tipo"]),
                          _t("dk.wipe.m." + C.metodi(d)[0])])
        ex = ["%s (%s)" % (d["nome"], _t("dk.wipe.no." + d["escluso"]))
              for d in tutti if d["escluso"] and d["escluso"] != "tipo"]
        esclusi.set_text(_t("dk.wipe.excluded", l=", ".join(ex)) if ex else "")
        if not ctx["dischi"]:
            stato.set_text(_t("dk.wipe.none"))
        else:
            stato.set_text("")
            tree.get_selection().select_path(Gtk.TreePath.new_first())
        aggiorna()

    def metodo():
        return c_metodo.get_active_id() or ""

    def aggiorna(*_a):
        d = disco_sel()
        ctx["sel"] = d
        if d is not None and c_metodo.nxs_per != d["path"]:
            c_metodo.nxs_per = d["path"]
            c_metodo.remove_all()
            for m in C.metodi(d):
                c_metodo.append(m, _t("dk.wipe.m." + m))
            c_metodo.set_active(0)
        if d is None:
            c_metodo.nxs_per = None
            c_metodo.remove_all()
        m = metodo()
        l_livello.set_text(_t("dk.wipe.lv." + C.LIVELLO[m]) if m else "-")
        nota.set_text(_t("dk.wipe.ssd_note") if d and m == "sovrascrittura"
                      and d["tipo"] in ("ssd", "nvme", "usb", "sd") else "")
        pac = C.serve_pacchetto(m) if m else ""
        if pac:
            l_pac.set_text(_t("dk.wipe.need_pkg", p=pac))
            b_pac.set_label(_t("dk.wipe.install", p=pac))
            b_pac.nxs_pac = pac
            pacchetto.show_all()
        else:
            pacchetto.hide()
        if d is None:
            l_irr.set_text("")
        elif not d["seriale"]:
            l_irr.set_markup('<span foreground="#ff5a8a"><b>%s</b></span>'
                             % GLib.markup_escape_text(_t("dk.wipe.no_serial")))
        else:
            l_irr.set_markup('<span foreground="#ff5a8a"><b>%s</b></span> %s' % (
                GLib.markup_escape_text(_t("dk.wipe.irrev")),
                GLib.markup_escape_text(_t("dk.wipe.type_serial", s=d["seriale"]))))
        ok = (d is not None and bool(d["seriale"]) and not ctx["busy"] and not pac
              and e_ser.get_text().strip() == d["seriale"]
              and bool(e_op.get_text().strip()))
        b_go.set_sensitive(ok)
        for w in (tree, c_metodo, c_verifica, e_op, e_rif, e_ser, b_agg, b_pac):
            w.set_sensitive(not ctx["busy"])

    c_metodo.nxs_per = None
    tree.get_selection().connect("changed", aggiorna)
    c_metodo.connect("changed", aggiorna)
    for e in (e_ser, e_op):
        e.connect("changed", aggiorna)

    def installa(_w):
        pac = getattr(b_pac, "nxs_pac", "")
        if not pac:
            return
        stato.set_text(_t("ia.installing", t=pac))
        b_pac.set_sensitive(False)

        def lavoro():
            r = subprocess.run(["doas", "apk", "add", pac], capture_output=True, text=True)
            def fine():
                stato.set_text(_t("ia.installed", t=pac) if r.returncode == 0
                               else _t("dk.wipe.err", e=(r.stderr or r.stdout).strip()[-200:]))
                b_pac.set_sensitive(True)
                aggiorna()
                return False
            GLib.idle_add(fine)
        threading.Thread(target=lavoro, daemon=True).start()

    def errore(codice):
        base = codice.split(":", 1)[0]
        testo = _t("dk.wipe.e." + base)
        return testo if testo != "dk.wipe.e." + base else codice

    def esegui(_w):
        d = ctx["sel"]
        if not d:
            return
        dlg = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.WARNING,
                                buttons=Gtk.ButtonsType.OK_CANCEL,
                                text=_t("dk.wipe.confirm_q", d=d["path"]))
        dlg.format_secondary_text(_t("dk.wipe.confirm_b", m=d["modello"] or d["nome"], s=d["seriale"]))
        r = dlg.run()
        dlg.destroy()
        if r != Gtk.ResponseType.OK:
            return
        m, perc = metodo(), c_verifica.get_active_id() or "1"
        operatore, rif = e_op.get_text().strip(), e_rif.get_text().strip()
        ctx["busy"] = True
        b_att.hide()
        avanz.set_fraction(0)
        avanz.set_text("")
        avanz.show()
        aggiorna()
        t0 = time.time()
        cmd = ["doas", "nxs-cancella-disco", d["path"], d["seriale"], "--metodo", m, "--verifica", perc]

        def su_riga(r):
            if r.startswith("AVANZ "):
                p, v = (r.split() + ["0", "0"])[1:3]
                avanz.set_fraction(int(p) / 100.0)
                avanz.set_text(_t("dk.wipe.progress", p=p, v=v))
            elif r.startswith("VERIFICA "):
                avanz.set_fraction(int(r.split()[1]) / 100.0)
                avanz.set_text("%s%%" % r.split()[1])
            elif r.startswith("PASSO "):
                passo = r.split()[1]
                stato.set_text(_t("dk.wipe.step." + passo))
                if passo in ("verifica", "campione-prima"):
                    avanz.set_fraction(0)
            return False

        def lavoro():
            esito, ultimo_err = None, ""
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, bufsize=1, start_new_session=True)
                ctx["proc"] = p
                for r in p.stdout:
                    r = r.replace("\r", "").strip()
                    if r.startswith("ESITO "):
                        try:
                            esito = json.loads(r[6:])
                        except ValueError:
                            pass
                    elif r.startswith("ERRORE "):
                        ultimo_err = r[7:]
                    elif r:
                        GLib.idle_add(su_riga, r)
                p.wait()
            except OSError as ex:
                ultimo_err = str(ex)
            html = ""
            if esito is not None:
                try:
                    html, _imp = C.attestato(esito, operatore, rif, testi=_t)
                except Exception as ex:                     # noqa: BLE001
                    ultimo_err = "attestato: %s" % ex
            GLib.idle_add(fine, esito, html, ultimo_err, time.time() - t0)

        def fine(esito, html, err, _durata):
            ctx["busy"] = False
            ctx["proc"] = None
            avanz.hide()
            if esito is not None and html:
                ctx["attestato"] = html
                stato.set_text(_t("dk.wipe.done_ok" if esito.get("ok") else "dk.wipe.done_ko", f=html))
                b_att.show()
                e_ser.set_text("")
            else:
                stato.set_text(_t("dk.wipe.err", e=errore(err) if err else _t("dk.wipe.e.annullato")))
            ricarica()
            return False

        threading.Thread(target=lavoro, daemon=True).start()

    def precedenti(_w):
        _apri(str(C.cartella_attestati()))

    def chiudi(_w, _ev):
        if ctx["busy"]:
            stato.set_text(_t("dk.wipe.busy"))
            return True                         # non si chiude a meta' cancellazione
        return False

    b_pac.connect("clicked", installa)
    b_go.connect("clicked", esegui)
    b_prec.connect("clicked", precedenti)
    b_agg.connect("clicked", ricarica)
    b_att.connect("clicked", lambda _w: _apri(ctx["attestato"]))
    win.connect("delete-event", chiudi)

    win.show_all()
    ricarica()
    return win


def main():
    w = open_cancella()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()


if __name__ == "__main__":
    main()
