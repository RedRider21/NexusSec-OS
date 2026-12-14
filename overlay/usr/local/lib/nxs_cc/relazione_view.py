# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Centro di Controllo -> "Relazione di pentest".

Elenco dei reperti ricavati dai risultati degli strumenti (nxs_relazione.model),
revisione (confermato / falso positivo / da verificare + nota) e generazione
della relazione HTML (nxs_relazione.report) e della mappa dell'incarico
(nxs_relazione.mappa). Solo GTK3 qui.
"""
from __future__ import annotations

import datetime as _dt
import os
import subprocess

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from nxs_cc.common import panel_window  # noqa: E402
from nxs_relazione import model as M, report as R  # noqa: E402

try:
    from nxs_i18n import t as _t, current_lang as _lingua
except Exception:                          # noqa: BLE001
    def _t(key, **kw):
        return key

    def _lingua():
        return "it"

LINGUE = (("it", "Italiano"), ("en", "English"), ("fr", "Français"), ("es", "Español"), ("de", "Deutsch"))
STATI = ("", "confermato", "falso", "da verificare")


def _lab(testo="", classe="nxs-val"):
    l = Gtk.Label(label=testo)
    l.set_xalign(0)
    l.set_line_wrap(True)
    l.get_style_context().add_class(classe)
    return l


def _periodo(attivo):
    if not attivo:
        return None, None
    try:
        from nxs_profiles import perimetro as P
        d = P.carica()
        return P._data(d.get("dal") or ""), P._data(d.get("al") or "")
    except Exception:                      # noqa: BLE001
        return None, None


def open_relazione(_btn=None):
    win, body = panel_window(_t("cc.t.relazione"), 980, 720)
    try:                                   # pratica a cui si riferisce (nxs_pratiche)
        from nxs_pratiche import corrente as _pc
        _e = _pc.etichetta()
        _pl = Gtk.Label(label=_t("pt.in_use", e=_e) if _e else _t("pt.free"))
        _pl.set_xalign(0); _pl.get_style_context().add_class("nxs-card-title")
        body.pack_start(_pl, False, False, 0)
    except Exception:                      # noqa: BLE001
        pass
    stato = {"cartella": str(M.loot()), "reperti": []}

    body.pack_start(_lab(_t("rl.ui.intro")), False, False, 0)

    riga = Gtk.Box(spacing=8)
    riga.pack_start(_lab(_t("rl.ui.folder"), "nxs-key"), False, False, 0)
    lab_cart = _lab(stato["cartella"])
    riga.pack_start(lab_cart, True, True, 0)
    b_scegli = Gtk.Button(label=_t("rl.ui.choose"))
    b_rileggi = Gtk.Button(label=_t("rl.ui.reload"))
    riga.pack_start(b_scegli, False, False, 0)
    riga.pack_start(b_rileggi, False, False, 0)
    body.pack_start(riga, False, False, 0)

    conteggio = _lab("", "nxs-key")
    body.pack_start(conteggio, False, False, 0)

    # gravita', titolo, dove, strumenti, revisione, id
    store = Gtk.ListStore(str, str, str, str, str, str)
    tv = Gtk.TreeView(model=store)
    for i, k in enumerate(("rl.col.sev", "rl.col.finding", "rl.col.where", "rl.tools", "rl.ui.col.state")):
        c = Gtk.TreeViewColumn(_t(k), Gtk.CellRendererText(), text=i)
        c.set_resizable(True)
        if i == 1:
            c.set_expand(True)
        tv.append_column(c)
    sw = Gtk.ScrolledWindow()
    sw.set_min_content_height(330)
    sw.add(tv)
    body.pack_start(sw, True, True, 0)

    dett = _lab("")
    dett.set_selectable(True)
    body.pack_start(dett, False, False, 0)

    rev_box = Gtk.Box(spacing=8)
    pulsanti = {}
    for st, k in (("confermato", "rl.ui.confirm"), ("falso", "rl.ui.false"), ("da verificare", "rl.ui.check")):
        b = Gtk.Button(label=_t(k))
        pulsanti[st] = b
        rev_box.pack_start(b, False, False, 0)
    nota = Gtk.Entry()
    nota.set_placeholder_text(_t("rl.ui.note_ph"))
    rev_box.pack_start(nota, True, True, 0)
    body.pack_start(rev_box, False, False, 0)

    opz = Gtk.Box(spacing=12)
    opz.pack_start(_lab(_t("rl.ui.lang"), "nxs-key"), False, False, 0)
    cb_lingua = Gtk.ComboBoxText()
    for cod, nome in LINGUE:
        cb_lingua.append(cod, nome)
    try:
        cb_lingua.set_active_id(_lingua() or "it")
    except Exception:                      # noqa: BLE001
        cb_lingua.set_active_id("it")
    if cb_lingua.get_active_id() is None:
        cb_lingua.set_active_id("it")
    opz.pack_start(cb_lingua, False, False, 0)
    ck_info = Gtk.CheckButton(label=_t("rl.ui.info"))
    ck_info.set_active(True)
    ck_per = Gtk.CheckButton(label=_t("rl.ui.period"))
    opz.pack_start(ck_info, False, False, 0)
    opz.pack_start(ck_per, False, False, 0)
    body.pack_start(opz, False, False, 0)

    fondo = Gtk.Box(spacing=8)
    esito = _lab("")
    fondo.pack_start(esito, True, True, 0)
    b_map = Gtk.Button(label=_t("rl.ui.map"))
    b_map.set_tooltip_text(_t("rl.ui.map_sub"))
    fondo.pack_start(b_map, False, False, 0)
    b_gen = Gtk.Button(label=_t("rl.ui.gen"))
    b_gen.get_style_context().add_class("suggested-action")
    fondo.pack_start(b_gen, False, False, 0)
    body.pack_start(fondo, False, False, 0)

    T = R._Testi(_lingua() if callable(_lingua) else "it")

    def selezionato():
        mod, it = tv.get_selection().get_selected()
        return mod[it][5] if it else None

    def carica(*_a):
        dal, al = _periodo(ck_per.get_active())
        rac = M.raccogli(stato["cartella"], dal, al)
        rev = M.revisione()
        stato["reperti"] = {r["id"]: r for r in rac.reperti.values()}
        stato["raccolta"] = rac
        store.clear()
        for r in M.ordina(rac.reperti.values()):
            st = rev.get(r["id"], {}).get("stato", "")
            store.append([T("rl.sev." + r["gravita"]), R.titolo(r, T),
                          r["host"] + (":" + r["porta"] if r["porta"] else ""),
                          ", ".join(sorted(x for x in r["strumenti"] if x)),
                          T("rl.st." + st.replace(" ", "_")) if st else "", r["id"]])
        if rac.reperti or rac.host:
            conteggio.set_text(_t("rl.ui.count", n=len(rac.reperti), f=len(rac.fonti),
                                  h=len(rac.host), c=len(rac.credenziali)))
        else:
            conteggio.set_text(_t("rl.ui.empty"))
        dett.set_text("")

    def mostra(_sel):
        rid = selezionato()
        r = stato["reperti"].get(rid) if rid else None
        if not r:
            return
        parti = []
        if r["descrizione"]:
            parti.append(r["descrizione"])
        if r["evidenza"]:
            parti.append(_t("rl.evidence") + ": " + r["evidenza"][:400])
        parti.append(_t("rl.fix") + " " + R.rimedio(r, T))
        dett.set_text("\n".join(parti))
        nota.set_text(M.revisione().get(rid, {}).get("nota", ""))

    def segna(stato_nuovo):
        rid = selezionato()
        if not rid:
            return
        d = M.revisione()
        v = d.get(rid, {})
        v["stato"] = stato_nuovo
        v["nota"] = nota.get_text().strip()
        d[rid] = v
        M.salva_revisione(d)
        mod, it = tv.get_selection().get_selected()
        if it:
            mod[it][4] = T("rl.st." + stato_nuovo.replace(" ", "_"))

    def salva_nota(*_a):
        rid = selezionato()
        if not rid:
            return
        d = M.revisione()
        v = d.get(rid, {})
        v["nota"] = nota.get_text().strip()
        d[rid] = v
        M.salva_revisione(d)

    def scegli(*_a):
        dlg = Gtk.FileChooserDialog(title=_t("rl.ui.folder"), parent=win,
                                    action=Gtk.FileChooserAction.SELECT_FOLDER)
        dlg.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        dlg.set_current_folder(stato["cartella"] if os.path.isdir(stato["cartella"]) else os.path.expanduser("~"))
        if dlg.run() == Gtk.ResponseType.OK:
            stato["cartella"] = dlg.get_filename()
            lab_cart.set_text(stato["cartella"])
            carica()
        dlg.destroy()

    def genera(*_a):
        dal, al = _periodo(ck_per.get_active())
        try:
            dest, imp, dati = R.salva(cb_lingua.get_active_id() or "it", stato["cartella"], dal, al,
                                      ck_info.get_active())
        except Exception as ex:            # noqa: BLE001
            esito.set_text(str(ex))
            return
        esito.set_text(_t("rl.ui.done", file=dest) + "  SHA-256 " + imp[:16])
        try:
            subprocess.Popen(["nxs-browser", "file://" + dest], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def mappa(*_a):
        try:
            from nxs_relazione import mappa as MP
            dest, imp, _d = MP.salva(cb_lingua.get_active_id() or "it", stato["cartella"], ck_info.get_active())
        except Exception as ex:            # noqa: BLE001
            esito.set_text(str(ex))
            return
        esito.set_text(_t("rl.map.done", file=dest) + "  SHA-256 " + imp[:16])
        try:
            subprocess.Popen(["nxs-browser", "file://" + dest], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    tv.get_selection().connect("changed", mostra)
    for st, b in pulsanti.items():
        b.connect("clicked", lambda _b, s=st: segna(s))
    nota.connect("activate", salva_nota)
    b_scegli.connect("clicked", scegli)
    b_rileggi.connect("clicked", carica)
    ck_per.connect("toggled", carica)
    b_gen.connect("clicked", genera)
    b_map.connect("clicked", mappa)

    try:
        from nxs_cc import guida
        guida.pulsante(win, "relazione", lambda: "inizio")
    except Exception:                      # noqa: BLE001
        pass
    carica()
    win.show_all()
    return win
