# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Pratiche - finestre GTK3.

open_pratiche()        archivio: clienti a sinistra, pratiche a destra
dialogo_nuova()        nuova pratica: tipologie a scelta multipla (una
                       pratica per tipologia, dati comuni scritti una volta)
open_scheda(numero)    scheda: Riepilogo, Cliente, Perimetro, Registro,
                       Risultati, Relazione (Forense: Caso forense)

Perimetro e relazione si modificano con le viste di sempre, che seguono la
pratica APERTA (nxs_pratiche.corrente): per questo modificarli chiede prima
di aprire la pratica.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from nxs_cc.common import icon_button, info_dialog, panel_window  # noqa: E402
from nxs_pratiche import corrente, model as M  # noqa: E402

try:
    from nxs_i18n import t as _t
except Exception:                          # noqa: BLE001
    def _t(key, **kw):
        return key

_FINESTRE = []          # archivi aperti: si aggiornano dopo ogni cambio


def _tipo(t):
    return _t("pt.t." + t)


def _lab(testo="", classe="nxs-val", wrap=True):
    l = Gtk.Label(label=testo)
    l.set_xalign(0)
    l.set_line_wrap(wrap)
    l.set_selectable(False)
    l.get_style_context().add_class(classe)
    return l


def _chiedi(parent, titolo, corpo=""):
    d = Gtk.MessageDialog(transient_for=parent, modal=True,
                          message_type=Gtk.MessageType.QUESTION,
                          buttons=Gtk.ButtonsType.YES_NO, text=titolo)
    if corpo:
        d.format_secondary_text(corpo)
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.YES


def _errore(parent, e):
    info_dialog(_t("pt.err"), str(e), "error", parent)


def _aggiorna_tutto():
    for f in list(_FINESTRE):
        try:
            f()
        except Exception:                               # noqa: BLE001
            pass


def _apri_file(percorso):
    """Cartelle col file manager di NexusSec, HTML col browser."""
    p = str(percorso)
    cmd = ["nxs-files", p] if os.path.isdir(p) else ["nxs-browser", "file://" + p]
    try:
        subprocess.Popen(cmd, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        subprocess.Popen(["xdg-open", p], start_new_session=True)


def apri_con_conferma(parent, numero) -> bool:
    """Apre la pratica; se ce n'e' un'altra aperta chiede prima."""
    gia = corrente.aperta()
    if gia == numero:
        return True
    if gia and not _chiedi(parent, _t("pt.switch_q", a=gia, b=numero)):
        return False
    try:
        M.apri(numero)
    except ValueError as e:
        _errore(parent, e)
        return False
    _aggiorna_tutto()
    return True


# --------------------------------------------------------------- cliente
def dialogo_cliente(parent, cl=None):
    """Crea o modifica un cliente. Ritorna il cliente salvato o None."""
    d = Gtk.Dialog(title=_t("pt.k.title"), transient_for=parent, modal=True)
    d.add_buttons(_t("pt.cancel"), Gtk.ResponseType.CANCEL, _t("pt.save"), Gtk.ResponseType.OK)
    d.set_default_size(520, -1)
    box = d.get_content_area()
    for m in ("top", "bottom", "start", "end"):
        getattr(box, "set_margin_" + m)(12)
    g = Gtk.Grid(column_spacing=10, row_spacing=8)
    box.pack_start(g, True, True, 0)
    campi = {}
    for i, k in enumerate(M.CAMPI_CLIENTE):
        g.attach(_lab(_t("pt.k." + k), "nxs-key", wrap=False), 0, i, 1, 1)
        e = Gtk.Entry()
        e.set_hexpand(True)
        e.set_text((cl or {}).get(k, ""))
        g.attach(e, 1, i, 1, 1)
        campi[k] = e
    if cl:
        box.pack_start(_lab(_t("pt.k.everywhere")), False, False, 6)
    d.show_all()
    while True:
        if d.run() != Gtk.ResponseType.OK:
            d.destroy()
            return None
        dati = {k: e.get_text() for k, e in campi.items()}
        if cl:
            dati["id"] = cl["id"]
        try:
            nuovo = M.salva_cliente(dati)
        except ValueError as e:
            _errore(d, e)
            continue
        d.destroy()
        _aggiorna_tutto()
        return nuovo


def dialogo_clienti(parent):
    d = Gtk.Dialog(title=_t("pt.k.list"), transient_for=parent, modal=True)
    d.add_buttons(_t("v.close") if _t("v.close") != "v.close" else "OK", Gtk.ResponseType.CLOSE)
    d.set_default_size(560, 420)
    box = d.get_content_area()
    for m in ("top", "bottom", "start", "end"):
        getattr(box, "set_margin_" + m)(12)
    store = Gtk.ListStore(str, str, str, int)        # id, nome, referente, n. pratiche
    tv = Gtk.TreeView(model=store)
    for i, tit in ((1, _t("pt.k.ragione")), (2, _t("pt.k.referente")), (3, _t("pt.title"))):
        c = Gtk.TreeViewColumn(tit, Gtk.CellRendererText(), text=i)
        c.set_expand(i == 1)
        tv.append_column(c)
    sc = Gtk.ScrolledWindow(); sc.add(tv); sc.set_vexpand(True); sc.set_size_request(-1, 240)
    box.pack_start(sc, True, True, 0)

    def carica():
        store.clear()
        tutte = M.pratiche()
        for c in M.clienti():
            store.append([c["id"], c.get("ragione", ""), c.get("referente", ""),
                          sum(1 for p in tutte if p.get("cliente") == c["id"])])

    def sel():
        m, it = tv.get_selection().get_selected()
        return M.cliente(m[it][0]) if it else None

    riga = Gtk.Box(spacing=8)
    b_n = icon_button(_t("pt.k.new"), "list-add-symbolic", primary=True)
    b_m = icon_button(_t("pt.k.edit"), "document-edit-symbolic")
    b_e = icon_button(_t("pt.k.delete"), "user-trash-symbolic")
    b_n.connect("clicked", lambda _b: (dialogo_cliente(d), carica()))
    b_m.connect("clicked", lambda _b: (sel() and dialogo_cliente(d, sel()), carica()))

    def elimina(_b):
        c = sel()
        if not c or not _chiedi(d, _t("pt.k.delete") + ": " + c.get("ragione", "") + "?"):
            return
        try:
            M.elimina_cliente(c["id"])
        except ValueError as e:
            _errore(d, e)
        carica()
        _aggiorna_tutto()
    b_e.connect("clicked", elimina)
    for b in (b_n, b_m, b_e):
        riga.pack_start(b, False, False, 0)
    box.pack_start(riga, False, False, 6)
    carica()
    d.show_all()
    d.run()
    d.destroy()


# --------------------------------------------------------------- nuova
def dialogo_nuova(parent, cliente_id=None):
    """Nuova pratica con tipologie a scelta multipla. Ritorna i numeri creati."""
    d = Gtk.Dialog(title=_t("pt.n.title"), transient_for=parent, modal=True)
    d.add_button(_t("pt.cancel"), Gtk.ResponseType.CANCEL)
    b_ok = d.add_button(_t("pt.n.create"), Gtk.ResponseType.OK)
    b_ok.get_style_context().add_class("nxs-primary")
    d.set_default_size(640, -1)
    box = d.get_content_area()
    for m in ("top", "bottom", "start", "end"):
        getattr(box, "set_margin_" + m)(14)
    box.set_spacing(8)
    g = Gtk.Grid(column_spacing=10, row_spacing=8)
    box.pack_start(g, False, False, 0)
    r = 0

    # cliente
    g.attach(_lab(_t("pt.n.client"), "nxs-key", wrap=False), 0, r, 1, 1)
    rc = Gtk.Box(spacing=8)
    combo = Gtk.ComboBoxText(); combo.set_hexpand(True)
    b_cl = Gtk.Button(label=_t("pt.n.new_client"))
    rc.pack_start(combo, True, True, 0); rc.pack_start(b_cl, False, False, 0)
    g.attach(rc, 1, r, 1, 1); r += 1

    def riempi_clienti(scegli=None):
        combo.remove_all()
        for c in M.clienti():
            combo.append(c["id"], c.get("ragione", ""))
        if scegli:
            combo.set_active_id(scegli)
        elif combo.get_active() < 0 and M.clienti():
            combo.set_active(0)
    riempi_clienti(cliente_id)

    def nuovo_cliente(_b):
        c = dialogo_cliente(d)
        if c:
            riempi_clienti(c["id"])
    b_cl.connect("clicked", nuovo_cliente)

    # tipologie: pulsanti a scelta multipla
    g.attach(_lab(_t("pt.n.types"), "nxs-key", wrap=False), 0, r, 1, 1)
    flow = Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE)
    flow.set_max_children_per_line(5); flow.set_column_spacing(6); flow.set_row_spacing(6)
    toggles = {}
    for t in M.TIPOLOGIE:
        tb = Gtk.ToggleButton(label=_tipo(t))
        toggles[t] = tb
        flow.add(tb)
    g.attach(flow, 1, r, 1, 1); r += 1

    campi = {}
    for k, ph in (("oggetto", "pt.n.subject_ph"), ("riferimento", "")):
        g.attach(_lab(_t("pt.n.subject" if k == "oggetto" else "pt.n.ref"), "nxs-key", wrap=False), 0, r, 1, 1)
        e = Gtk.Entry(); e.set_hexpand(True)
        if ph:
            e.set_placeholder_text(_t(ph))
        g.attach(e, 1, r, 1, 1); r += 1
        campi[k] = e
    g.attach(_lab(_t("pt.n.from") + " / " + _t("pt.n.to"), "nxs-key", wrap=False), 0, r, 1, 1)
    rd = Gtk.Box(spacing=8)
    for k in ("dal", "al"):
        e = Gtk.Entry(); e.set_placeholder_text(_t("pt.n.date_ph")); e.set_width_chars(12)
        rd.pack_start(e, False, False, 0)
        campi[k] = e
    g.attach(rd, 1, r, 1, 1); r += 1
    lab_op = _lab(_t("pt.n.operator"), "nxs-key", wrap=False)
    e_op = Gtk.Entry(); e_op.set_text(os.environ.get("USER", ""))
    g.attach(lab_op, 0, r, 1, 1); g.attach(e_op, 1, r, 1, 1); r += 1

    # forense: tipo di caso scelto ADESSO (la catena vale dall'apertura)
    fr_cs = Gtk.Frame(label=_t("cs.cert.type"))
    gc = Gtk.Grid(column_spacing=10, row_spacing=6)
    for m in ("top", "bottom", "start", "end"):
        getattr(gc, "set_margin_" + m)(8)
    fr_cs.add(gc)
    ck_cert = Gtk.CheckButton(label=_t("cs.cert.type_cert")); ck_cert.set_active(True)
    gc.attach(ck_cert, 0, 0, 2, 1)
    gc.attach(_lab(_t("cs.cert.type_cert_d"), "nxs-val"), 0, 1, 2, 1)
    cs_campi = {}
    for i, (k, tit, ph) in enumerate((("qualifica", "cs.cert.f_role", "cs.cert.ph_role"),
                                      ("luogo", "cs.cert.f_place", "cs.cert.ph_place"),
                                      ("presenti", "cs.cert.f_present", "cs.cert.ph_present")), 2):
        gc.attach(_lab(_t(tit), "nxs-key", wrap=False), 0, i, 1, 1)
        e = Gtk.Entry(); e.set_hexpand(True); e.set_placeholder_text(_t(ph))
        gc.attach(e, 1, i, 1, 1)
        cs_campi[k] = e
    ck_tsa = Gtk.CheckButton(label=_t("cs.cert.tsa")); ck_tsa.set_active(True)
    gc.attach(ck_tsa, 0, 5, 2, 1)
    ck_cert.connect("toggled", lambda b: [w.set_sensitive(b.get_active())
                                          for w in list(cs_campi.values()) + [ck_tsa]])

    # perimetro (solo se serve)
    fr = Gtk.Frame(label=_t("pt.n.scope"))
    gp = Gtk.Grid(column_spacing=10, row_spacing=6)
    for m in ("top", "bottom", "start", "end"):
        getattr(gp, "set_margin_" + m)(8)
    fr.add(gp)
    per = {}
    for i, (k, tit, ph) in enumerate((("reti", "pt.n.nets", "pt.n.nets_ph"),
                                      ("domini", "pt.n.domains", ""),
                                      ("esclusi", "pt.n.excl", ""),
                                      ("orario", "pt.n.hours", "pt.n.hours_ph"))):
        gp.attach(_lab(_t(tit), "nxs-key", wrap=False), 0, i, 1, 1)
        e = Gtk.Entry(); e.set_hexpand(True)
        if ph:
            e.set_placeholder_text(_t(ph))
        gp.attach(e, 1, i, 1, 1)
        per[k] = e
    chk = Gtk.CheckButton(label=_t("pt.n.limit")); chk.set_active(True)
    gp.attach(chk, 0, 4, 2, 1)
    box.pack_start(fr, False, False, 0)
    box.pack_start(fr_cs, False, False, 0)

    anteprima = _lab("", "nxs-val")
    box.pack_start(anteprima, False, False, 0)
    box.pack_start(_lab(_t("pt.n.copy_note"), "nxs-footer"), False, False, 0)

    def scelte():
        return [t for t in M.TIPOLOGIE if toggles[t].get_active()]

    def aggiorna(*_a):
        sc = scelte()
        for t, tb in toggles.items():
            tb.set_label(("✓ " if tb.get_active() else "") + _tipo(t))
        fr.set_visible(any(t in M.CON_PERIMETRO for t in sc))
        lab_op.set_visible("forense" in sc); e_op.set_visible("forense" in sc)
        fr_cs.set_visible("forense" in sc)
        b_ok.set_sensitive(bool(sc))
        if not sc:
            anteprima.set_text("")
            b_ok.set_label(_t("pt.n.create"))
            return
        nums = M.prossimi_numeri(len(sc))
        testa = _t("pt.n.preview1") if len(sc) == 1 else _t("pt.n.preview", n=len(sc))
        anteprima.set_text(testa + "\n" + "\n".join("   %s   %s" % (n, _tipo(t)) for n, t in zip(nums, sc)))
        b_ok.set_label(_t("pt.n.create") if len(sc) == 1 else _t("pt.n.create_n", n=len(sc)))
    for tb in toggles.values():
        tb.connect("toggled", aggiorna)

    d.show_all()
    aggiorna()
    while True:
        if d.run() != Gtk.ResponseType.OK:
            d.destroy()
            return []
        cid = combo.get_active_id()
        if not cid:
            _errore(d, _t("pt.n.no_client"))
            continue
        dati = {k: e.get_text() for k, e in campi.items()}
        dati["operatore"] = e_op.get_text().strip()
        dati["certificabile"] = ck_cert.get_active()
        dati["tsa"] = ck_cert.get_active() and ck_tsa.get_active()
        for k, e in cs_campi.items():
            dati[k] = e.get_text().strip()
        perim = {k: e.get_text() for k, e in per.items()}
        perim["limite"] = "perimetro" if chk.get_active() else "nessuno"
        try:
            nums = M.nuove(cid, scelte(), dati, perim)
        except (ValueError, OSError) as e:
            _errore(d, e)
            continue
        d.destroy()
        if apri_con_conferma(parent, nums[0]):
            pass
        _aggiorna_tutto()
        return nums


# --------------------------------------------------------------- archivio
def open_pratiche(_btn=None):
    win, body = panel_window(_t("pt.title"), 980, 640)
    stato = {"cliente": None, "stato": None}

    testa = Gtk.Box(spacing=8)
    sub = _lab("", "nxs-footer", wrap=False)
    testa.pack_start(sub, True, True, 0)
    b_cli = icon_button(_t("pt.clients"), "system-users-symbolic")
    b_new = icon_button(_t("pt.new"), "list-add-symbolic", primary=True)
    testa.pack_start(b_cli, False, False, 0)
    testa.pack_start(b_new, False, False, 0)
    body.pack_start(testa, False, False, 0)

    corpo = Gtk.Box(spacing=12)
    body.pack_start(corpo, True, True, 0)

    # sinistra: clienti + stato
    sx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    sx.set_size_request(220, -1)
    sx.pack_start(_lab(_t("pt.clients").upper(), "nxs-section", wrap=False), False, False, 0)
    lista_cl = Gtk.ListBox()
    lista_cl.set_selection_mode(Gtk.SelectionMode.SINGLE)
    scl = Gtk.ScrolledWindow(); scl.add(lista_cl); scl.set_vexpand(True); scl.set_size_request(-1, 240)
    sx.pack_start(scl, True, True, 0)
    sx.pack_start(_lab(_t("pt.state").upper(), "nxs-section", wrap=False), False, False, 0)
    cb_stato = Gtk.ComboBoxText()
    cb_stato.append("", _t("pt.s.all"))
    for s in M.STATI:
        cb_stato.append(s, _t("pt.s." + s))
    cb_stato.set_active(0)
    sx.pack_start(cb_stato, False, False, 0)
    corpo.pack_start(sx, False, False, 0)

    # destra: ricerca + elenco + azioni
    dx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    corpo.pack_start(dx, True, True, 0)
    cerca = Gtk.SearchEntry(); cerca.set_placeholder_text(_t("pt.search"))
    dx.pack_start(cerca, False, False, 0)
    store = Gtk.ListStore(str, str, str, str, str, str)
    filtro = store.filter_new()
    tv = Gtk.TreeView(model=filtro)
    for i, tit in enumerate((_t("pt.c.number"), _t("pt.c.type"), _t("pt.c.client"),
                             _t("pt.c.subject"), _t("pt.c.dates"), _t("pt.state"))):
        c = Gtk.TreeViewColumn(tit, Gtk.CellRendererText(), text=i)
        c.set_resizable(True)
        c.set_expand(i == 3)
        tv.append_column(c)
    stv = Gtk.ScrolledWindow(); stv.add(tv); stv.set_vexpand(True); stv.set_size_request(-1, 240)
    dx.pack_start(stv, True, True, 0)
    vuoto = _lab(_t("pt.empty"), "nxs-footer")
    vuoto.set_no_show_all(True)
    dx.pack_start(vuoto, False, False, 0)

    azioni = Gtk.Box(spacing=8)
    b_apri = icon_button(_t("pt.open"), "folder-open-symbolic", primary=True)
    b_scheda = icon_button(_t("pt.card"), "document-properties-symbolic")
    b_parte = icon_button(_t("pt.park"), "media-playback-pause-symbolic")
    b_parte.set_tooltip_text(_t("pt.park_tip"))
    b_chiudi = icon_button(_t("pt.close"), "emblem-ok-symbolic")
    b_esp = icon_button(_t("pt.export"), "document-save-as-symbolic")
    b_del = icon_button(_t("pt.delete"), "user-trash-symbolic")
    for b in (b_apri, b_scheda, b_parte, b_chiudi, b_esp, b_del):
        azioni.pack_start(b, False, False, 0)
    dx.pack_start(azioni, False, False, 0)
    piede = _lab("", "nxs-footer", wrap=False)
    body.pack_start(piede, False, False, 0)

    def visibile(m, it, _d):
        q = cerca.get_text().strip().lower()
        return not q or q in " ".join(m[it][i] for i in range(6)).lower()
    filtro.set_visible_func(visibile)
    cerca.connect("search-changed", lambda *_: filtro.refilter())

    def selezionata():
        m, it = tv.get_selection().get_selected()
        return m[it][0] if it else None

    def ricarica():
        cl = {c["id"]: c for c in M.clienti()}
        tutte = M.pratiche()
        aperta = corrente.aperta()
        # clienti
        for r in lista_cl.get_children():
            lista_cl.remove(r)
        voci = [(None, _t("pt.all"), len(tutte))] + [
            (c["id"], c.get("ragione", ""), sum(1 for p in tutte if p.get("cliente") == c["id"]))
            for c in cl.values()]
        voci.sort(key=lambda v: (v[0] is not None, v[1].lower()))
        for cid, nome, n in voci:
            row = Gtk.ListBoxRow()
            row.cid = cid
            h = Gtk.Box(spacing=6)
            h.set_margin_top(4); h.set_margin_bottom(4); h.set_margin_start(6); h.set_margin_end(6)
            h.pack_start(_lab(nome, "nxs-val", wrap=False), True, True, 0)
            h.pack_start(_lab(str(n), "nxs-footer", wrap=False), False, False, 0)
            row.add(h)
            lista_cl.add(row)
            if cid == stato["cliente"]:
                lista_cl.select_row(row)
        lista_cl.show_all()
        # pratiche
        store.clear()
        mostrate = 0
        for p in tutte:
            if stato["cliente"] and p.get("cliente") != stato["cliente"]:
                continue
            if stato["stato"] and p.get("stato") != stato["stato"]:
                continue
            st = _t("pt.s.aperta") if p["numero"] == aperta else _t("pt.s." + p.get("stato", "in_corso"))
            store.append([p["numero"], _tipo(p.get("tipologia", "")),
                          cl.get(p.get("cliente"), {}).get("ragione", "?"), p.get("oggetto", ""),
                          "%s – %s" % (M.data_it(p.get("dal", "")), M.data_it(p.get("al", ""))), st])
            mostrate += 1
        vuoto.set_visible(not tutte)
        sub.set_text(_t("pt.sub", n=len(tutte), c=len(cl), a=aperta or _t("pt.none_open")))
        piede.set_text(_t("pt.footer", p=str(M.base())))

    def su_cliente(_l, row):
        if row is None:
            return
        if stato["cliente"] != row.cid:
            stato["cliente"] = row.cid
            GLib.idle_add(lambda: (ricarica(), False)[1])
    lista_cl.connect("row-activated", su_cliente)
    lista_cl.connect("row-selected", su_cliente)
    cb_stato.connect("changed", lambda c: (stato.__setitem__("stato", c.get_active_id() or None), ricarica()))

    def serve():
        n = selezionata()
        if not n:
            info_dialog(_t("pt.pick"), "", "info", win)
        return n

    def apri(_b=None):
        n = serve()
        if n and apri_con_conferma(win, n):
            open_scheda(n)

    def scheda(_b=None):
        n = serve()
        if n:
            open_scheda(n)

    def parte(_b):
        M.metti_da_parte()
        _aggiorna_tutto()

    def chiudi(_b):
        n = serve()
        if n:
            chiudi_pratica(win, n)

    def esporta(_b):
        n = serve()
        if not n:
            return
        try:
            p = M.esporta(n)
            info_dialog(_t("pt.exported", p=str(p)), "", "info", win)
        except (ValueError, OSError) as e:
            _errore(win, e)

    def elimina(_b):
        n = serve()
        if not n or not _chiedi(win, _t("pt.delete_q", n=n)):
            return
        try:
            M.elimina(n)
        except (ValueError, OSError) as e:
            _errore(win, e)
        _aggiorna_tutto()

    b_apri.connect("clicked", apri)
    b_scheda.connect("clicked", scheda)
    b_parte.connect("clicked", parte)
    b_chiudi.connect("clicked", chiudi)
    b_esp.connect("clicked", esporta)
    b_del.connect("clicked", elimina)
    tv.connect("row-activated", lambda *_: scheda())
    b_cli.connect("clicked", lambda _b: dialogo_clienti(win))
    b_new.connect("clicked", lambda _b: dialogo_nuova(win, stato["cliente"]))

    _FINESTRE.append(ricarica)
    win.connect("destroy", lambda *_: _FINESTRE.remove(ricarica) if ricarica in _FINESTRE else None)
    ricarica()
    win.show_all()
    vuoto.set_visible(not M.pratiche())
    return win


def chiudi_pratica(parent, numero):
    if not _chiedi(parent, _t("pt.close_q", n=numero), _t("pt.close_body")):
        return False
    try:
        imp = M.chiudi(numero)
    except (ValueError, OSError) as e:
        _errore(parent, e)
        return False
    _aggiorna_tutto()
    info_dialog(_t("pt.closed_ok", p=str(imp)), "", "info", parent)
    return True


# --------------------------------------------------------------- scheda
def _fasi(p, c):
    """[(fatto, testo)] per il Riepilogo."""
    allegati = [f for f in (c / "allegati").glob("*") if f.is_file()]
    lanci = 0
    try:
        from nxs_profiles import registro
        lanci = sum(1 for v in registro.voci(c / "registro" / "registro-incarichi.jsonl")
                    if v.get("evento") == "fine")
    except Exception:                                   # noqa: BLE001
        pass
    relazioni = list((c / "relazione").glob("relazione-pentest-*.html"))
    out = [(bool(allegati), _t("pt.st.incarico"))]
    if p.get("tipologia") in M.CON_PERIMETRO:
        per = M._leggi_json(c / "perimetro.json", {})
        out.append((bool(per.get("reti") or per.get("domini")), _t("pt.st.perimetro")))
    if p.get("tipologia") == "forense":
        reperti = list((c / "caso" / "immagini").glob("*")) + list((c / "caso" / "reperti").glob("*"))
        out.append((bool(reperti), _t("pt.st.caso")))
    out.append((lanci > 0, _t("pt.st.lavoro", n=lanci)))
    out.append(((c / "relazione" / "revisione.json").exists(), _t("pt.st.revisione")))
    out.append((p.get("stato") == "chiusa" or bool(relazioni), _t("pt.st.relazione")))
    return out


def _griglia(coppie):
    g = Gtk.Grid(column_spacing=14, row_spacing=6)
    for i, (k, v) in enumerate(coppie):
        g.attach(_lab(k, "nxs-key", wrap=False), 0, i, 1, 1)
        l = _lab(v)
        l.set_selectable(True)
        g.attach(l, 1, i, 1, 1)
    return g


def open_scheda(numero):
    p = M.pratica(numero)
    if not p:
        return None
    c = M.cartella(numero)
    win, body = panel_window("%s · %s" % (numero, _tipo(p.get("tipologia", ""))), 980, 680)

    testa = Gtk.Box(spacing=8)
    info = _lab("", "nxs-val")
    testa.pack_start(info, True, True, 0)
    b_apri = icon_button(_t("pt.open"), "folder-open-symbolic", primary=True)
    b_parte = icon_button(_t("pt.park"), "media-playback-pause-symbolic")
    b_parte.set_tooltip_text(_t("pt.park_tip"))
    b_chiudi = icon_button(_t("pt.close"), "emblem-ok-symbolic")
    for b in (b_apri, b_parte, b_chiudi):
        testa.pack_start(b, False, False, 0)
    body.pack_start(testa, False, False, 0)
    stato_lab = _lab("", "nxs-footer")
    body.pack_start(stato_lab, False, False, 0)

    nb = Gtk.Notebook()
    body.pack_start(nb, True, True, 0)
    ricarica_pagine = []

    def pagina(titolo):
        bx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("top", "bottom", "start", "end"):
            getattr(bx, "set_margin_" + m)(12)
        nb.append_page(bx, Gtk.Label(label=titolo))
        return bx

    def serve_aperta():
        if corrente.aperta() == numero:
            return True
        if (M.pratica(numero) or {}).get("stato") == "chiusa":
            return False
        return _chiedi(win, _t("pt.need_open_q")) and apri_con_conferma(win, numero)

    # ---- Riepilogo
    pg = pagina(_t("pt.tab.summary"))
    fasi_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    pg.pack_start(_lab(_t("pt.steps"), "nxs-card-title", wrap=False), False, False, 0)
    pg.pack_start(fasi_box, False, False, 0)
    pg.pack_start(_lab(_t("pt.data"), "nxs-card-title", wrap=False), False, False, 6)
    gd = Gtk.Grid(column_spacing=10, row_spacing=6)
    dati_e = {}
    for i, (k, tit) in enumerate((("oggetto", "pt.n.subject"), ("dal", "pt.n.from"),
                                  ("al", "pt.n.to"), ("riferimento", "pt.n.ref"), ("note", "pt.k.note"))):
        gd.attach(_lab(_t(tit), "nxs-key", wrap=False), 0, i, 1, 1)
        e = Gtk.Entry(); e.set_hexpand(True)
        gd.attach(e, 1, i, 1, 1)
        dati_e[k] = e
    pg.pack_start(gd, False, False, 0)
    ra = Gtk.Box(spacing=8)
    b_salva = icon_button(_t("pt.save"), "document-save-symbolic")
    b_all = icon_button(_t("pt.attach"), "mail-attachment-symbolic")
    ra.pack_start(b_salva, False, False, 0); ra.pack_start(b_all, False, False, 0)
    pg.pack_start(ra, False, False, 0)
    lab_all = _lab("", "nxs-footer")
    pg.pack_start(lab_all, False, False, 0)

    def r_riepilogo(pp):
        for w in fasi_box.get_children():
            w.destroy()
        for i, (fatto, testo) in enumerate(_fasi(pp, c), 1):
            fasi_box.pack_start(_lab(("✓  " if fatto else "%d.  " % i) + testo,
                                     "nxs-val" if fatto else "nxs-key", wrap=False), False, False, 0)
        fasi_box.show_all()
        for k, e in dati_e.items():
            v = pp.get(k, "")
            e.set_text(M.data_it(v) if k in ("dal", "al") else v)
            e.set_sensitive(pp.get("stato") != "chiusa")
        b_salva.set_sensitive(pp.get("stato") != "chiusa")
        b_all.set_sensitive(pp.get("stato") != "chiusa")
        al = sorted(f.name for f in (c / "allegati").glob("*") if f.is_file())
        lab_all.set_text(_t("pt.attachments", l=", ".join(al) if al else _t("pt.no_attach")))
    ricarica_pagine.append(r_riepilogo)

    def salva_dati(_b):
        try:
            M.aggiorna(numero, {k: e.get_text() for k, e in dati_e.items()})
        except ValueError as e:
            _errore(win, e)
            return
        aggiorna()

    def allega(_b):
        fc = Gtk.FileChooserDialog(title=_t("pt.attach"), transient_for=win,
                                   action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons(_t("pt.cancel"), Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        fc.set_select_multiple(True)
        if fc.run() == Gtk.ResponseType.OK:
            import shutil
            for f in fc.get_filenames():
                dest = c / "allegati" / os.path.basename(f)
                shutil.copy2(f, dest)
                os.chmod(dest, 0o600)
                try:
                    from nxs_profiles import registro
                    registro.annota("pratica-allegato", pratica=numero, file=dest.name,
                                    sha256=M.sha256(dest),
                                    _in=c / "registro" / "registro-incarichi.jsonl")
                except Exception:                       # noqa: BLE001
                    pass
        fc.destroy()
        aggiorna()
    b_salva.connect("clicked", salva_dati)
    b_all.connect("clicked", allega)

    # ---- Cliente
    pg = pagina(_t("pt.tab.client"))
    cli_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    pg.pack_start(cli_box, False, False, 0)
    b_cli = icon_button(_t("pt.k.edit"), "document-edit-symbolic")
    pg.pack_start(b_cli, False, False, 0)
    pg.pack_start(_lab(_t("pt.k.everywhere"), "nxs-footer"), False, False, 0)
    link_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    pg.pack_start(link_box, False, False, 6)

    def r_cliente(pp):
        for w in cli_box.get_children() + link_box.get_children():
            w.destroy()
        cl = M.cliente(pp.get("cliente", "")) or {}
        cli_box.pack_start(_griglia([(_t("pt.k." + k), cl.get(k, "")) for k in M.CAMPI_CLIENTE]),
                           False, False, 0)
        for tit, nums in ((_t("pt.linked"), pp.get("collegate", [])),
                          (_t("pt.others"), [x["numero"] for x in M.pratiche(cliente=cl.get("id"))
                                             if x["numero"] != numero
                                             and x["numero"] not in pp.get("collegate", [])])):
            if not nums:
                continue
            link_box.pack_start(_lab(tit, "nxs-card-title", wrap=False), False, False, 0)
            for n in nums:
                q = M.pratica(n) or {}
                b = Gtk.Button(label="%s · %s · %s" % (n, _tipo(q.get("tipologia", "")), q.get("oggetto", "")))
                b.set_halign(Gtk.Align.START)
                b.connect("clicked", lambda _b, n=n: open_scheda(n))
                link_box.pack_start(b, False, False, 0)
        cli_box.show_all(); link_box.show_all()
    ricarica_pagine.append(r_cliente)
    b_cli.connect("clicked", lambda _b: (dialogo_cliente(win, M.cliente(p.get("cliente", ""))), aggiorna()))

    # ---- Perimetro (o Caso forense)
    if p.get("tipologia") == "forense":
        pg = pagina(_t("pt.tab.case"))
        pg.pack_start(_lab(_t("pt.case.intro")), False, False, 0)
        b_caso = icon_button(_t("pt.case.open"), "folder-documents-symbolic", primary=True)
        b_caso.set_halign(Gtk.Align.START)
        pg.pack_start(b_caso, False, False, 0)

        def apri_caso(_b):
            from nxs_case.view import open_case
            open_case(cartella=str(c / "caso"))
        b_caso.connect("clicked", apri_caso)
    else:
        pg = pagina(_t("pt.tab.scope"))
        per_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        pg.pack_start(per_box, False, False, 0)
        b_per = icon_button(_t("pt.scope_edit"), "find-location-symbolic", primary=True)
        b_per.set_halign(Gtk.Align.START)
        pg.pack_start(b_per, False, False, 0)

        def r_perimetro(pp):
            for w in per_box.get_children():
                w.destroy()
            if pp.get("tipologia") not in M.CON_PERIMETRO:
                per_box.pack_start(_lab(_t("pt.scope_none")), False, False, 0)
                b_per.set_visible(False)
            else:
                d = M._leggi_json(c / "perimetro.json", {})
                per_box.pack_start(_griglia([
                    (_t("pt.n.nets"), ", ".join(d.get("reti", []))),
                    (_t("pt.n.domains"), ", ".join(d.get("domini", []))),
                    (_t("pt.n.excl"), ", ".join(d.get("esclusi", []))),
                    (_t("pt.n.hours"), d.get("orario", "")),
                    (_t("pt.limit"), _t("pt.limit_on") if d.get("limite") == "perimetro" else _t("pt.limit_off")),
                ]), False, False, 0)
                b_per.set_sensitive(pp.get("stato") != "chiusa")
            per_box.show_all()
        ricarica_pagine.append(r_perimetro)

        def modifica_perimetro(_b):
            if serve_aperta():
                from nxs_cc.perimetro_view import open_perimetro
                w = open_perimetro()
                if w is not None:
                    w.connect("destroy", lambda *_: aggiorna())
        b_per.connect("clicked", modifica_perimetro)

    # ---- Registro
    pg = pagina(_t("pt.tab.journal"))
    lab_catena = _lab("", "nxs-footer")
    pg.pack_start(lab_catena, False, False, 0)
    st_reg = Gtk.ListStore(str, str, str, str, str)
    tv_reg = Gtk.TreeView(model=st_reg)
    for i, tit in enumerate((_t("pt.j.time"), _t("pt.j.event"), _t("pt.j.tool"), _t("pt.j.cmd"), _t("pt.j.result"))):
        col = Gtk.TreeViewColumn(tit, Gtk.CellRendererText(), text=i)
        col.set_resizable(True); col.set_expand(i == 3)
        tv_reg.append_column(col)
    sr = Gtk.ScrolledWindow(); sr.add(tv_reg); sr.set_vexpand(True); sr.set_size_request(-1, 240)
    pg.pack_start(sr, True, True, 0)

    def r_registro(_pp):
        st_reg.clear()
        f = c / "registro" / "registro-incarichi.jsonl"
        try:
            from nxs_profiles import registro
            for v in registro.voci(f):
                st_reg.append([v.get("utc", ""), v.get("evento", v.get("errore", "")),
                               str(v.get("strumento", "")), str(v.get("comando", "")),
                               str(v.get("esito", ""))])
            ok, msg = registro.verifica(f) if f.exists() else (True, ["—"])
            lab_catena.set_text(_t("pt.chain", m="; ".join(msg)))
        except Exception as e:                          # noqa: BLE001
            lab_catena.set_text(str(e))
    ricarica_pagine.append(r_registro)

    # ---- Risultati
    pg = pagina(_t("pt.tab.results"))
    st_ris = Gtk.ListStore(str, str)
    tv_ris = Gtk.TreeView(model=st_ris)
    for i, tit in enumerate((_t("pt.r.file"), _t("pt.r.size"))):
        col = Gtk.TreeViewColumn(tit, Gtk.CellRendererText(), text=i)
        col.set_expand(i == 0)
        tv_ris.append_column(col)
    sris = Gtk.ScrolledWindow(); sris.add(tv_ris); sris.set_vexpand(True); sris.set_size_request(-1, 240)
    pg.pack_start(sris, True, True, 0)
    b_cart = icon_button(_t("pt.r.folder"), "folder-symbolic")
    b_cart.set_halign(Gtk.Align.START)
    b_cart.connect("clicked", lambda _b: _apri_file(c / "risultati"))
    pg.pack_start(b_cart, False, False, 0)

    def r_risultati(_pp):
        st_ris.clear()
        rad = c / "risultati"
        for f in sorted(rad.rglob("*"))[:2000]:
            if f.is_file():
                n = f.stat().st_size
                st_ris.append([str(f.relative_to(rad)),
                               "%.1f MB" % (n / 1048576) if n > 1048576 else "%.1f KB" % (n / 1024)])
    ricarica_pagine.append(r_risultati)

    # ---- Relazione
    pg = pagina(_t("pt.tab.report"))
    st_rel = Gtk.ListStore(str)
    tv_rel = Gtk.TreeView(model=st_rel)
    tv_rel.append_column(Gtk.TreeViewColumn(_t("pt.r.file"), Gtk.CellRendererText(), text=0))
    srel = Gtk.ScrolledWindow(); srel.add(tv_rel); srel.set_vexpand(True); srel.set_size_request(-1, 240)
    lab_rel = _lab("", "nxs-footer")
    pg.pack_start(lab_rel, False, False, 0)
    pg.pack_start(srel, True, True, 0)
    rr = Gtk.Box(spacing=8)
    b_gen = icon_button(_t("pt.rep.make"), "x-office-document-symbolic", primary=True)
    b_map = icon_button(_t("rl.ui.map"), "network-workgroup-symbolic")
    b_map.set_tooltip_text(_t("rl.ui.map_sub"))
    b_vedi = icon_button(_t("pt.rep.view"), "document-open-symbolic")
    rr.pack_start(b_gen, False, False, 0); rr.pack_start(b_map, False, False, 0)
    rr.pack_start(b_vedi, False, False, 0)
    pg.pack_start(rr, False, False, 0)

    def r_relazione(pp):
        st_rel.clear()
        fs = sorted((c / "relazione").glob("*.html"), reverse=True)
        for f in fs:
            st_rel.append([f.name])
        lab_rel.set_text("" if fs else _t("pt.rep.none"))
        b_gen.set_sensitive(pp.get("stato") != "chiusa" and pp.get("tipologia") != "forense")
        b_gen.set_visible(pp.get("tipologia") != "forense")
        b_map.set_sensitive(pp.get("stato") != "chiusa" and pp.get("tipologia") != "forense")
        b_map.set_visible(pp.get("tipologia") != "forense")
    ricarica_pagine.append(r_relazione)

    def genera(_b):
        if serve_aperta():
            from nxs_cc.relazione_view import open_relazione
            w = open_relazione()
            if w is not None:
                w.connect("destroy", lambda *_: aggiorna())

    def mappa(_b):
        if not serve_aperta():
            return
        try:
            from nxs_i18n import current_lang
            lingua = current_lang() or "it"
        except Exception:                               # noqa: BLE001
            lingua = "it"
        try:
            from nxs_relazione import mappa as MP
            dest, _imp, _d = MP.salva(lingua)
        except Exception as ex:                         # noqa: BLE001
            lab_rel.set_text(str(ex))
            return
        aggiorna()
        _apri_file(dest)

    def vedi(_b):
        m, it = tv_rel.get_selection().get_selected()
        if it:
            _apri_file(c / "relazione" / m[it][0])
    b_gen.connect("clicked", genera)
    b_map.connect("clicked", mappa)
    b_vedi.connect("clicked", vedi)
    tv_rel.connect("row-activated", lambda *_: vedi(None))

    # ---- stato e azioni
    def aggiorna():
        pp = M.pratica(numero)
        if not pp:
            win.destroy()
            return
        cl = M.cliente(pp.get("cliente", "")) or {}
        info.set_text("%s · %s · %s – %s" % (cl.get("ragione", ""), pp.get("oggetto", ""),
                                              M.data_it(pp.get("dal", "")), M.data_it(pp.get("al", ""))))
        chiusa = pp.get("stato") == "chiusa"
        aperta = corrente.aperta() == numero
        if chiusa:
            diff = M.verifica(numero)
            stato_lab.set_text(_t("pt.is_closed", d=pp.get("chiusa_il", "")[:10],
                                  v=_t("pt.intact") if not diff else _t("pt.changed", n=len(diff))))
        else:
            stato_lab.set_text(_t("pt.is_open") if aperta else _t("pt.not_open"))
        b_apri.set_visible(not chiusa and not aperta)
        b_parte.set_visible(aperta)
        b_chiudi.set_visible(not chiusa)
        for f in ricarica_pagine:
            try:
                f(pp)
            except Exception as e:                      # noqa: BLE001
                print("scheda %s: %s" % (numero, e), file=sys.stderr)

    b_apri.connect("clicked", lambda _b: apri_con_conferma(win, numero) and aggiorna())
    b_parte.connect("clicked", lambda _b: (M.metti_da_parte(), _aggiorna_tutto()))
    b_chiudi.connect("clicked", lambda _b: chiudi_pratica(win, numero) and aggiorna())

    _FINESTRE.append(aggiorna)
    win.connect("destroy", lambda *_: _FINESTRE.remove(aggiorna) if aggiorna in _FINESTRE else None)
    win.show_all()
    aggiorna()
    return win


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("nuova", "new"):
        nums = dialogo_nuova(None)
        if nums:
            w = open_scheda(nums[0])
            if w:
                w.connect("destroy", Gtk.main_quit)
                Gtk.main()
        return 0
    w = open_scheda(argv[0]) if argv else open_pratiche()
    if w is None:
        w = open_pratiche()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
    return 0
