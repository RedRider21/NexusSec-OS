# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Presidio NIS2 - interfaccia GTK3 (stile sobrio del Centro di Controllo).

Quattro schede: Controlli di base, Perimetro, Notifiche, Rapporto. Le
operazioni lunghe girano in un thread; la finestra resta sempre usabile.
"""
from __future__ import annotations

import csv
import re
import threading
import webbrowser
from datetime import datetime

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Pango  # noqa: E402

from nxs_cc.common import panel_window, icon_button, info_dialog, have, run_bg
from nxs_presidio import misure, model, notifiche, perimetro, rapporto, rete

try:
    from nxs_i18n import t as _t
except Exception:                # noqa: BLE001
    def _t(key, **kw):
        return key

# toni medi: si leggono sia sui temi scuri sia su quelli chiari (skin coordinate)
ROSSO, ARANCIO, VERDE, GRIGIO, CIANO = "#e0245e", "#d98a00", "#22a06b", "#7f95a3", "#1497b8"
COL = {"urgente": ROSSO, "migliorare": ARANCIO, "ok": VERDE}


def _lab(testo, classe="nxs-val", wrap=True, markup=False):
    l = Gtk.Label()
    (l.set_markup if markup else l.set_text)(testo)
    l.set_xalign(0); l.set_line_wrap(wrap)
    l.get_style_context().add_class(classe)
    return l


def _esc(s):
    return GLib.markup_escape_text(str(s if s is not None else ""))


def _colore(testo, c, grassetto=True):
    t = _esc(testo)
    return '<span foreground="%s">%s</span>' % (c, "<b>%s</b>" % t if grassetto else t)


def _liv(l):
    return _colore(_t("pr.liv." + l), COL.get(l, GRIGIO))


def _tabella(cols, alt=220, markup=(), exp=0, minw=None):
    """TreeView a colonne di testo; l'ultima colonna (nascosta) tiene un id."""
    st = Gtk.ListStore(*([str] * (len(cols) + 1)))
    tv = Gtk.TreeView(model=st)
    for i, c in enumerate(cols):
        r = Gtk.CellRendererText(); r.set_property("ellipsize", Pango.EllipsizeMode.END)
        col = Gtk.TreeViewColumn(c, r, **({"markup": i} if i in markup else {"text": i}))
        col.set_resizable(True); col.set_expand(i == exp)
        if i in markup:
            col.set_min_width(120)
        if minw and i in minw:
            col.set_min_width(minw[i])
        tv.append_column(col)
    sc = Gtk.ScrolledWindow(); sc.set_size_request(-1, alt); sc.add(tv)
    sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    return sc, tv, st


def _riga(*w, exp=None):
    b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    for i, x in enumerate(w):
        b.pack_start(x, i == exp, i == exp, 0)
    return b


def _pagina():
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p.set_margin_top(10); p.set_margin_start(6); p.set_margin_end(6); p.set_margin_bottom(6)
    return p


def _riquadro(titolo_markup, *righe):
    f = Gtk.Frame(); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    v.set_margin_top(6); v.set_margin_bottom(6); v.set_margin_start(10); v.set_margin_end(10)
    t = _lab(titolo_markup, markup=True); v.pack_start(t, False, False, 0)
    labs = []
    for r in righe:
        l = _lab(r, markup=True); v.pack_start(l, False, False, 0); labs.append(l)
    f.add(v)
    return f, t, labs


def _apri_file(p):
    if have("nxs-browser"):
        run_bg(["nxs-browser", "file://" + str(p)])
    else:
        webbrowser.open("file://" + str(p))


def _dove(x):
    d = x.get("dove")
    if isinstance(d, list):
        return d[0] if len(d) == 1 else _t("pr.n_dove", n=len(d), primo=d[0]) if d else ""
    return d or ""


# ======================================================== finestra ente
def dialogo_ente(parent, ente=None):
    """Crea o modifica l'ente. Ritorna l'ente salvato o None."""
    nuovo = ente is None
    ente = dict(ente or {})
    d = Gtk.Dialog(title=_t("pr.ente_new") if nuovo else _t("pr.ente_edit"), transient_for=parent, modal=True)
    d.add_button(_t("pr.cancel"), Gtk.ResponseType.CANCEL)
    d.add_button(_t("pr.save"), Gtk.ResponseType.OK)
    d.set_default_size(620, -1)
    box = d.get_content_area(); box.set_spacing(8)
    for m in ("set_margin_top", "set_margin_bottom", "set_margin_start", "set_margin_end"):
        getattr(box, m)(14)
    box.pack_start(_lab(_t("pr.ente_intro")), False, False, 0)
    g = Gtk.Grid(column_spacing=10, row_spacing=6)
    campi = {}

    def campo(r, chiave, etich, ph="", valore=""):
        g.attach(_lab(etich, "nxs-key", False), 0, r, 1, 1)
        e = Gtk.Entry(); e.set_hexpand(True); e.set_placeholder_text(ph); e.set_text(valore)
        g.attach(e, 1, r, 1, 1); campi[chiave] = e

    campo(0, "nome", _t("pr.f.nome"), _t("pr.ph.nome"), ente.get("nome", ""))
    g.attach(_lab(_t("pr.f.tipo"), "nxs-key", False), 0, 1, 1, 1)
    tipo = Gtk.ComboBoxText()
    for k in model.TIPI:
        tipo.append(k, _t("pr.tipo." + k))
    tipo.set_active_id(ente.get("tipo", "importante")); g.attach(tipo, 1, 1, 1, 1)
    campo(2, "settore", _t("pr.f.settore"), _t("pr.ph.settore"), ente.get("settore", ""))
    campo(3, "referente", _t("pr.f.referente"), _t("pr.ph.referente"), ente.get("referente", ""))
    campo(4, "dpo", _t("pr.f.dpo"), _t("pr.ph.dpo"), ente.get("dpo", ""))
    campo(5, "reti", _t("pr.f.reti"), _t("pr.ph.reti"),
          ", ".join(ente.get("reti") or rete.reti_locali()))
    campo(6, "domini", _t("pr.f.domini"), _t("pr.ph.domini"), ", ".join(ente.get("domini", [])))
    box.pack_start(g, False, False, 0)
    aut = Gtk.CheckButton(label=_t("pr.f.autorizzato"))
    aut.set_active(bool(ente.get("autorizzato")))
    aut.get_child().set_line_wrap(True)
    box.pack_start(aut, False, False, 0)
    d.show_all()
    while True:
        if d.run() != Gtk.ResponseType.OK:
            d.destroy(); return None
        nome = campi["nome"].get_text().strip()
        if not nome:
            info_dialog(_t("pr.missing"), _t("pr.missing_name"), "warning", d); continue
        reti = [x for x in campi["reti"].get_text().replace(";", ",").split(",") if x.strip()]
        try:
            rete.host_da_reti(reti)
        except ValueError as e:
            info_dialog(_t("pr.bad_net"), str(e), "warning", d); continue
        ente.update({"nome": nome, "tipo": tipo.get_active_id(),
                     "settore": campi["settore"].get_text().strip(),
                     "referente": campi["referente"].get_text().strip(),
                     "dpo": campi["dpo"].get_text().strip(), "reti": reti,
                     "domini": [x for x in campi["domini"].get_text().replace(";", ",").replace(" ", ",").split(",") if x.strip()]})
        if aut.get_active() and not ente.get("autorizzato"):
            ente["autorizzato"] = model.iso()
        elif not aut.get_active():
            ente.pop("autorizzato", None)
        d.destroy()
        return model.salva_ente(ente)


def dialogo_scegli(parent):
    enti = model.elenco_enti()
    d = Gtk.Dialog(title=_t("pr.choose"), transient_for=parent, modal=True)
    d.add_button(_t("pr.ente_new"), 2)
    d.add_button(_t("pr.cancel"), Gtk.ResponseType.CANCEL)
    d.add_button(_t("pr.open"), Gtk.ResponseType.OK)
    d.set_default_size(460, 300)
    sc, tv, st = _tabella([_t("pr.col.ente"), _t("pr.col.tipo")], 220)
    for e in enti:
        st.append([e["nome"], _t("pr.tipo." + e.get("tipo", "importante")), e["sigla"]])
    d.get_content_area().pack_start(sc, True, True, 0)
    d.show_all()
    r = d.run()
    scelto = None
    if r == Gtk.ResponseType.OK:
        m, it = tv.get_selection().get_selected()
        if it:
            model.scegli_ente(m[it][2]); scelto = "ok"
    elif r == 2:
        scelto = "nuovo"
    d.destroy()
    return scelto


# ================================================= autovalutazione
def dialogo_autovalutazione(parent, ente):
    risp = dict(model.autovalutazione(ente))
    d = Gtk.Dialog(title=_t("pr.av.title"), transient_for=parent, modal=True)
    d.add_button(_t("pr.cancel"), Gtk.ResponseType.CANCEL)
    d.add_button(_t("pr.save"), Gtk.ResponseType.OK)
    d.set_default_size(860, 640)
    area = d.get_content_area()
    area.pack_start(_lab(_t("pr.av.intro")), False, False, 6)
    sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    for m in ("set_margin_top", "set_margin_bottom", "set_margin_start", "set_margin_end"):
        getattr(v, m)(10)
    scelte = {}
    for qid, cod, peso in misure.DOMANDE:
        v.pack_start(_lab("<b>%s</b>  %s" % (_esc(cod), _esc(_t("pr.q.%s.t" % qid))), markup=True), False, False, 0)
        r = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        primo = None
        for val in misure.RISPOSTE:
            b = Gtk.RadioButton.new_with_label_from_widget(primo, _t("pr.risp." + val))
            primo = primo or b
            b.set_active(risp.get(qid) == val)
            b.connect("toggled", lambda w, q=qid, x=val: w.get_active() and scelte.__setitem__(q, x))
            r.pack_start(b, False, False, 0)
        nessuna = Gtk.RadioButton.new_from_widget(primo)       # stato "senza risposta"
        nessuna.set_no_show_all(True)
        if qid not in risp:
            nessuna.set_active(True)
        r.pack_start(nessuna, False, False, 0)
        v.pack_start(r, False, False, 0)
        h = _lab(_t("pr.q.%s.r" % qid), "nxs-key"); v.pack_start(h, False, False, 0)
        v.pack_start(Gtk.Separator(), False, False, 0)
    sc.add(v); area.pack_start(sc, True, True, 0)
    d.show_all()
    if d.run() == Gtk.ResponseType.OK:
        risp.update(scelte)
        model.salva_autovalutazione(ente, risp)
        d.destroy(); return True
    d.destroy(); return False


# ======================================================== inventario
def dialogo_inventario(parent, ente):
    c = model.controlli(ente)
    d = Gtk.Dialog(title=_t("pr.inv.title"), transient_for=parent, modal=True)
    d.add_button(_t("pr.export_csv"), 2)
    d.add_button(_t("pr.close"), Gtk.ResponseType.CLOSE)
    d.set_default_size(900, 520)
    sc, _tv, st = _tabella([_t("pr.col.ip"), _t("pr.col.nome"), _t("pr.col.mac"), _t("pr.col.tipo"),
                            _t("pr.col.porte"), _t("pr.col.web")], 420, exp=5)
    for x in c.get("inventario", []):
        st.append([x["ip"], x.get("nome", ""), x.get("mac", ""), _t("pr.dev." + x.get("tipo", "altro")),
                   " ".join(map(str, x.get("porte", []))), x.get("titolo") or x.get("server") or "", ""])
    a = d.get_content_area()
    a.pack_start(_lab(_t("pr.inv.intro")), False, False, 6)
    a.pack_start(sc, True, True, 0)
    d.show_all()
    while d.run() == 2:
        p = model.rapporti_dir(ente) / ("inventario-%s.csv" % model.timestamp())
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ip", "nome", "mac", "tipo", "porte", "web"])
            for x in c.get("inventario", []):
                w.writerow([x["ip"], x.get("nome", ""), x.get("mac", ""), x.get("tipo", ""),
                            " ".join(map(str, x.get("porte", []))), x.get("titolo") or x.get("server") or ""])
        info_dialog(_t("pr.saved"), str(p), "info", d)
    d.destroy()


# ================================================== nuovo incidente
def dialogo_incidente(parent, ente, inc=None):
    nuovo = inc is None
    d = Gtk.Dialog(title=_t("pr.inc.new") if nuovo else _t("pr.inc.edit"), transient_for=parent, modal=True)
    d.add_button(_t("pr.cancel"), Gtk.ResponseType.CANCEL)
    d.add_button(_t("pr.save"), Gtk.ResponseType.OK)
    d.set_default_size(680, -1)
    a = d.get_content_area(); a.set_spacing(6)
    for m in ("set_margin_top", "set_margin_bottom", "set_margin_start", "set_margin_end"):
        getattr(a, m)(14)
    a.pack_start(_lab(_t("pr.inc.intro")), False, False, 0)
    g = Gtk.Grid(column_spacing=10, row_spacing=6)
    inc = dict(inc or {})
    voci = {}
    righe = [("descrizione", _t("pr.inc.f.descrizione")), ("rilevato", _t("pr.inc.f.rilevato")),
             ("sistemi", _t("pr.inc.f.sistemi")), ("malevolo", _t("pr.inc.f.malevolo")),
             ("transfrontaliero", _t("pr.inc.f.transfrontaliero")), ("gravita", _t("pr.inc.f.gravita")),
             ("indicatori", _t("pr.inc.f.indicatori")), ("interessati", _t("pr.inc.f.interessati")),
             ("causa", _t("pr.inc.f.causa")), ("misure", _t("pr.inc.f.misure"))]
    for r, (k, et) in enumerate(righe):
        g.attach(_lab(et, "nxs-key", False), 0, r, 1, 1)
        e = Gtk.Entry(); e.set_hexpand(True)
        if k == "rilevato":
            e.set_text(datetime.now().strftime("%d/%m/%Y %H:%M") if nuovo else model.locale(inc.get("rilevato")))
            e.set_placeholder_text("gg/mm/aaaa hh:mm")
        else:
            e.set_text(inc.get(k, ""))
        g.attach(e, 1, r, 1, 1); voci[k] = e
    a.pack_start(g, False, False, 0)
    dp = Gtk.CheckButton(label=_t("pr.inc.f.dati")); dp.set_active(bool(inc.get("dati_personali")))
    a.pack_start(dp, False, False, 0)
    d.show_all()
    while True:
        if d.run() != Gtk.ResponseType.OK:
            d.destroy(); return None
        desc = voci["descrizione"].get_text().strip()
        try:
            ril = datetime.strptime(voci["rilevato"].get_text().strip(), "%d/%m/%Y %H:%M").astimezone()
        except ValueError:
            info_dialog(_t("pr.missing"), _t("pr.inc.bad_date"), "warning", d); continue
        if not desc:
            info_dialog(_t("pr.missing"), _t("pr.inc.no_desc"), "warning", d); continue
        rilevato = model.iso(ril)
        if nuovo:
            inc = model.nuovo_incidente(ente, desc, rilevato, voci["sistemi"].get_text(), dp.get_active())
        inc.update({k: voci[k].get_text().strip() for k in voci if k != "rilevato"})
        inc["rilevato"] = rilevato
        inc["dati_personali"] = dp.get_active()
        model.salva_incidente(ente, inc)
        model.registra("presidio-incidente", ente=ente.get("nome"), incidente=inc["id"],
                       azione="nuovo" if nuovo else "modifica")
        d.destroy()
        return inc


def dialogo_violazioni(parent, ente):
    d = Gtk.Dialog(title=_t("pr.viol.title"), transient_for=parent, modal=True)
    d.add_button(_t("pr.export_csv"), 2)
    d.add_button(_t("pr.close"), Gtk.ResponseType.CLOSE)
    d.set_default_size(900, 460)
    sc, _tv, st = _tabella([_t("pr.col.quando"), _t("pr.col.incidente"), _t("pr.col.descrizione"),
                            _t("pr.col.valutazione"), _t("pr.col.notificata")], 340, exp=2)
    voci = model.violazioni(ente)
    for v in voci:
        st.append([model.locale(v.get("utc")), v.get("incidente", ""), v.get("descrizione", ""),
                   _t("pr.gdpr." + v.get("esito", "incompleto")),
                   _t("pr.yes") if v.get("garante") else _t("pr.no"), ""])
    a = d.get_content_area()
    a.pack_start(_lab(_t("pr.viol.intro")), False, False, 6)
    ok = model.verifica_violazioni(ente)
    a.pack_start(_lab(_colore(_t("pr.viol.ok") if ok else _t("pr.viol.bad"), VERDE if ok else ROSSO),
                      markup=True), False, False, 0)
    a.pack_start(sc, True, True, 0)
    d.show_all()
    while d.run() == 2:
        p = model.rapporti_dir(ente) / ("registro-violazioni-%s.csv" % model.timestamp())
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["utc", "incidente", "descrizione", "valutazione", "notificata_garante", "hash"])
            for v in voci:
                w.writerow([v.get("utc"), v.get("incidente"), v.get("descrizione"), v.get("esito"),
                            v.get("garante"), v.get("hash")])
        info_dialog(_t("pr.saved"), str(p), "info", d)
    d.destroy()


# =========================================================== finestra
def open_presidio(_btn=None):
    win, body = panel_window(_t("pr.title"), 1040, 740)
    ctx = {"ente": model.ente_corrente(), "busy": False, "inc": None}

    body.pack_start(_lab(_t("pr.intro")), False, False, 0)
    lbl_ente = _lab("", "nxs-key", True, True)
    b_mod = icon_button(_t("pr.ente_edit"), "document-edit-symbolic")
    b_cambia = icon_button(_t("pr.choose"), "document-open-symbolic")
    body.pack_start(_riga(lbl_ente, b_mod, b_cambia, exp=0), False, False, 0)

    nb = Gtk.Notebook()
    body.pack_start(nb, True, True, 0)
    # «?»: guida offline alla sezione della scheda in uso
    from nxs_cc import guida
    guida.pulsante(win, "presidio", lambda: ("controlli", "perimetro", "notifiche",
                                             "rapporto")[max(0, min(3, nb.get_current_page()))])
    prog = Gtk.ProgressBar(); prog.set_show_text(True); prog.set_text("")
    body.pack_start(prog, False, False, 0)
    stato = _lab("")
    body.pack_start(stato, False, False, 0)
    bottoni_lavoro = []

    # ---------------------------------------------------- 1. controlli
    p1 = _pagina()
    cont = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    numeri = {}
    for k, c in (("disp", CIANO), ("ok", VERDE), ("migliorare", ARANCIO), ("urgente", ROSSO)):
        f, t, (sotto,) = _riquadro("", _esc(_t("pr.cnt." + k)))
        numeri[k] = (t, c)
        cont.pack_start(f, True, True, 0)
    p1.pack_start(cont, False, False, 0)
    sc1, tv1, st1 = _tabella([_t("pr.col.controllo"), _t("pr.col.esito"), _t("pr.col.dove"), _t("pr.col.misura")],
                             230, markup=(1,), minw={2: 150, 3: 90})
    p1.pack_start(sc1, True, True, 0)
    det1 = _lab(_t("pr.click_hint"), "nxs-key", True, True)
    p1.pack_start(det1, False, False, 0)
    b_rete = icon_button(_t("pr.run_net"), "network-workgroup-symbolic", primary=True)
    b_av = icon_button(_t("pr.selfassess"), "emblem-documents-symbolic")
    b_inv = icon_button(_t("pr.inventory"), "view-list-symbolic")
    b_csv = icon_button(_t("pr.export_csv"), "document-save-symbolic")
    lbl_ult = _lab("", "nxs-key")
    p1.pack_start(_riga(b_rete, b_av, b_inv, b_csv, lbl_ult, exp=4), False, False, 0)
    bottoni_lavoro.append(b_rete)
    nb.append_page(p1, Gtk.Label(label=_t("pr.tab.checks")))

    # ---------------------------------------------------- 2. perimetro
    p2 = _pagina()
    p2.pack_start(_lab(_t("pr.per.intro")), False, False, 0)
    lbl_dom = _lab("", "nxs-key", True, True)
    b_dom = icon_button(_t("pr.per.domains"), "list-add-symbolic")
    p2.pack_start(_riga(lbl_dom, b_dom, exp=0), False, False, 0)
    sc2, tv2, st2 = _tabella([_t("pr.col.esito"), _t("pr.col.cosa"), _t("pr.col.dove"), _t("pr.col.dettaglio")],
                             250, markup=(0,), exp=1, minw={0: 190, 2: 200})
    p2.pack_start(sc2, True, True, 0)
    det2 = _lab(_t("pr.click_hint"), "nxs-key", True, True)
    p2.pack_start(det2, False, False, 0)
    b_per = icon_button(_t("pr.per.run"), "view-refresh-symbolic", primary=True)
    auto = Gtk.CheckButton(label=_t("pr.per.auto"))
    lbl_per = _lab("", "nxs-key")
    p2.pack_start(_riga(b_per, auto, lbl_per, exp=2), False, False, 0)
    bottoni_lavoro.append(b_per)
    nb.append_page(p2, Gtk.Label(label=_t("pr.tab.perimeter")))

    # ---------------------------------------------------- 3. notifiche
    p3 = _pagina()
    combo_inc = Gtk.ComboBoxText()
    b_inc_new = icon_button(_t("pr.inc.new"), "dialog-warning-symbolic", primary=True)
    b_inc_mod = icon_button(_t("pr.inc.edit"), "document-edit-symbolic")
    p3.pack_start(_riga(_lab(_t("pr.inc.label"), "nxs-key", False), combo_inc, b_inc_mod, b_inc_new, exp=1),
                  False, False, 0)
    lbl_inc = _lab("", "nxs-key", True, True)
    p3.pack_start(lbl_inc, False, False, 0)
    scad_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    p3.pack_start(scad_box, False, False, 0)
    colonne = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    # criteri di incidente significativo
    sig_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
    sig_box.pack_start(_lab("<b>%s</b>" % _esc(_t("pr.sig.title")), markup=True), False, False, 0)
    sig_chk = {}
    for k, solo_ess in notifiche.SIGNIFICATIVO:
        c = Gtk.CheckButton(label=_t("pr.sig." + k)); c.get_child().set_line_wrap(True)
        sig_chk[k] = (c, solo_ess); sig_box.pack_start(c, False, False, 0)
    lbl_sig = _lab("", "nxs-val", True, True); sig_box.pack_start(lbl_sig, False, False, 0)
    colonne.pack_start(sig_box, True, True, 0)
    # GDPR
    gd_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
    gd_box.pack_start(_lab("<b>%s</b>" % _esc(_t("pr.gdpr.title")), markup=True), False, False, 0)
    gd_chk = {}
    for k in notifiche.GDPR_DOMANDE:
        c = Gtk.CheckButton(label=_t("pr.gdpr.q." + k)); c.get_child().set_line_wrap(True)
        gd_chk[k] = c; gd_box.pack_start(c, False, False, 0)
    lbl_gd = _lab("", "nxs-val", True, True); gd_box.pack_start(lbl_gd, False, False, 0)
    colonne.pack_start(gd_box, True, True, 0)
    p3.pack_start(colonne, False, False, 0)
    p3.pack_start(_lab(_t("pr.inc.nosend"), "nxs-key"), False, False, 0)
    b_viol = icon_button(_t("pr.viol.add"), "list-add-symbolic")
    b_reg = icon_button(_t("pr.viol.title"), "x-office-address-book-symbolic")
    b_cart3 = icon_button(_t("pr.folder"), "folder-open-symbolic")
    p3.pack_start(_riga(b_viol, b_reg, b_cart3), False, False, 0)
    nb.append_page(p3, Gtk.Label(label=_t("pr.tab.notify")))

    # ---------------------------------------------------- 4. rapporto
    p4 = _pagina()
    p4.pack_start(_lab(_t("pr.rep.intro")), False, False, 0)
    b_rep = icon_button(_t("pr.rep.gen"), "document-properties-symbolic", primary=True)
    b_rep_apri = icon_button(_t("pr.rep.open"), "document-open-symbolic")
    b_cart = icon_button(_t("pr.folder"), "folder-open-symbolic")
    p4.pack_start(_riga(b_rep, b_rep_apri, b_cart), False, False, 0)
    lbl_rep = _lab("", "nxs-key")
    p4.pack_start(lbl_rep, False, False, 0)
    nb.append_page(p4, Gtk.Label(label=_t("pr.tab.report")))

    # ================================================== aggiornamenti
    def serve_ente(autorizzazione=False):
        e = ctx["ente"]
        if not e:
            nuovo = dialogo_ente(win)
            if not nuovo:
                return None
            ctx["ente"] = e = nuovo; aggiorna()
        if autorizzazione and not e.get("autorizzato"):
            info_dialog(_t("pr.no_auth"), _t("pr.no_auth_body"), "warning", win)
            return None
        return e

    def aggiorna():
        e = ctx["ente"]
        nb.set_sensitive(bool(e)); b_mod.set_sensitive(bool(e))
        if not e:
            lbl_ente.set_markup(_esc(_t("pr.no_ente")))
            return
        lbl_ente.set_markup(_t("pr.ente_bar", nome="<b>%s</b>" % _esc(e["nome"]),
                               tipo="<b>%s</b>" % _esc(_t("pr.tipo." + e.get("tipo", "importante"))),
                               ref=_esc(e.get("referente") or "—")))
        # controlli
        c = model.controlli(e)
        risp = model.autovalutazione(e)
        esiti = [dict(x, k="c." + x["k"]) for x in c.get("esiti", [])] + misure.esiti(risp)
        cnt = model.conteggi(esiti)
        valori = {"disp": c.get("dispositivi", "—"), "ok": cnt.get("ok", 0),
                  "migliorare": cnt.get("migliorare", 0), "urgente": cnt.get("urgente", 0)}
        for k, (lab, col) in numeri.items():
            lab.set_markup('<span size="x-large" foreground="%s"><b>%s</b></span>' % (col, valori[k]))
        st1.clear()
        ordine = {"urgente": 0, "migliorare": 1, "ok": 2}
        for x in sorted(esiti, key=lambda x: ordine.get(x["livello"], 3)):
            st1.append([_t("pr.%s.t" % x["k"]), _liv(x["livello"]),
                        _dove(x) if x["k"].startswith("c.") else _t("pr.risp." + x.get("risposta", "nonso")),
                        x.get("misura", ""), x["k"]])
        fatte, tot = misure.completezza(risp)
        lbl_ult.set_text(_t("pr.last_check", quando=model.locale(c.get("utc")) if c.get("utc") else _t("pr.never"),
                            fatte=fatte, tot=tot))
        # perimetro
        lbl_dom.set_markup(_t("pr.per.domlist", dom="<b>%s</b>" % _esc(" · ".join(e.get("domini", [])) or "—")))
        auto.set_active(bool(e.get("perimetro_auto")))
        per = model.perimetro(e)
        st2.clear()
        for x in sorted(per.get("esiti", []), key=lambda x: (not x.get("nuovo"), ordine.get(x["livello"], 3))):
            nuovo = _colore(_t("pr.new"), CIANO) + " " if x.get("nuovo") else ""
            st2.append([nuovo + _liv(x["livello"]), _t("pr.p.%s.t" % x["k"]), x["dove"], x.get("extra", ""),
                        "p." + x["k"]])
        if per.get("utc"):
            lbl_per.set_text(_t("pr.per.last", quando=model.locale(per["utc"]), n=per.get("novita", 0)) +
                             ("  ·  " + _t("pr.per.errors", n=len(per["errori"])) if per.get("errori") else ""))
        else:
            lbl_per.set_text(_t("pr.never"))
        aggiorna_incidenti()

    def aggiorna_incidenti(scegli=None):
        e = ctx["ente"]
        elenco = model.incidenti(e) if e else []
        attivo = scegli or (ctx["inc"] or {}).get("id")
        combo_inc.remove_all()
        for i in elenco:
            combo_inc.append(i["id"], "%s · %s" % (i["id"], i.get("descrizione", "")[:70]))
        if elenco:
            combo_inc.set_active_id(attivo if any(i["id"] == attivo for i in elenco) else elenco[0]["id"])
        else:
            ctx["inc"] = None
            mostra_incidente()

    def mostra_incidente(*_a):
        e = ctx["ente"]
        iid = combo_inc.get_active_id()
        inc = next((i for i in model.incidenti(e) if i["id"] == iid), None) if (e and iid) else None
        ctx["inc"] = inc
        for w in scad_box.get_children():
            scad_box.remove(w)
        for w in (b_inc_mod, b_viol, b_cart3, colonne):
            w.set_sensitive(bool(inc))
        ctx["carico"] = True
        if not inc:
            lbl_inc.set_text(_t("pr.inc.none"))
            for c, _s in sig_chk.values():
                c.set_active(False)
            for c in gd_chk.values():
                c.set_active(False)
            lbl_sig.set_text(""); lbl_gd.set_text("")
            ctx["carico"] = False
            return
        lbl_inc.set_markup(_t("pr.inc.bar", id="<b>%s</b>" % inc["id"], desc=_esc(inc.get("descrizione")),
                              quando=model.locale(inc.get("rilevato"))))
        for k, (c, solo_ess) in sig_chk.items():
            c.set_active(bool(inc.get("significativo", {}).get(k)))
            c.set_visible(not solo_ess or e.get("tipo") == "essenziale")
        for k, c in gd_chk.items():
            c.set_active(bool(inc.get("gdpr", {}).get(k)))
        ctx["carico"] = False
        valuta()
        ora = model.adesso()
        sig = notifiche.significativo(e, inc.get("significativo", {}))
        for tipo, quando in model.scadenze(inc):
            inviato = inc.get("inviati", {}).get(tipo)
            if inviato:
                riga = _colore(_t("pr.sent", quando=model.locale(inviato)), VERDE)
            elif tipo != "garante" and sig is False:
                riga = _colore(_t("pr.not_needed"), GRIGIO)
            elif tipo == "garante" and not notifiche.valuta_gdpr(inc.get("gdpr", {}))[1] and inc.get("gdpr", {}).get("dati") is not None:
                riga = _colore(_t("pr.not_needed"), GRIGIO)
            elif quando < ora:
                riga = _colore(_t("pr.overdue", quando=model.locale(quando)), ROSSO)
            else:
                ore = int((quando - ora).total_seconds() // 3600)
                testo = (_t("pr.due", quando=model.locale(quando), ore=ore) if ore < 48 else
                         _t("pr.due_days", quando=model.locale(quando), giorni=ore // 24))
                riga = _colore(testo, ROSSO if ore < 12 else ARANCIO if ore < 48 else GRIGIO)
            f, _t1, _l = _riquadro("<b>%s</b>" % _esc(_t("pr.dl." + tipo)), _esc(_t("pr.dl.%s.d" % tipo)), riga)
            v = f.get_child()
            bb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            b1 = Gtk.Button(label=_t("pr.draft")); b1.connect("clicked", on_bozza, tipo)
            b2 = Gtk.Button(label=_t("pr.mark_sent") if not inviato else _t("pr.unmark"))
            b2.connect("clicked", on_inviato, tipo)
            bb.pack_start(b1, False, False, 0); bb.pack_start(b2, False, False, 0)
            v.pack_start(bb, False, False, 4)
            scad_box.pack_start(f, True, True, 0)
        scad_box.show_all()

    def valuta(*_a):
        e, inc = ctx["ente"], ctx["inc"]
        if not inc:
            return
        sig = notifiche.significativo(e, inc.get("significativo", {}))
        lbl_sig.set_markup(_colore(_t("pr.sig.yes"), ROSSO) if sig else
                           _colore(_t("pr.sig.no"), VERDE) if sig is False else _esc(_t("pr.sig.unk")))
        esito, _g, interessati = notifiche.valuta_gdpr(inc.get("gdpr", {}))
        col = {"elevato": ROSSO, "rischio": ARANCIO, "improbabile": VERDE, "nessuno": VERDE}.get(esito, GRIGIO)
        lbl_gd.set_markup(_colore(_t("pr.gdpr." + esito), col) + "\n" + _esc(_t("pr.gdpr.disclaimer")))
        for k in ("cifrati", "particolari", "molti", "contenuta"):
            gd_chk[k].set_sensitive(bool(inc.get("gdpr", {}).get("dati")))

    def on_sig(_w):
        if ctx.get("carico") or not ctx["inc"]:
            return
        ctx["inc"]["significativo"] = {k: c.get_active() for k, (c, s) in sig_chk.items()
                                       if not s or ctx["ente"].get("tipo") == "essenziale"}
        model.salva_incidente(ctx["ente"], ctx["inc"]); mostra_incidente()

    def on_gd(_w):
        if ctx.get("carico") or not ctx["inc"]:
            return
        ctx["inc"]["gdpr"] = {k: c.get_active() for k, c in gd_chk.items()}
        ctx["inc"]["dati_personali"] = gd_chk["dati"].get_active()
        model.salva_incidente(ctx["ente"], ctx["inc"]); mostra_incidente()

    for c, _s in sig_chk.values():
        c.connect("toggled", on_sig)
    for c in gd_chk.values():
        c.connect("toggled", on_gd)

    # ======================================================= lavori lunghi
    def lavora(fn, titolo, fine_ok=None):
        if ctx["busy"]:
            return
        ctx["busy"] = True
        prog.set_fraction(0.0); prog.set_text(titolo)
        for b in bottoni_lavoro:
            b.set_sensitive(False)

        def avanza(fr, testo=""):
            GLib.idle_add(lambda: (prog.set_fraction(max(0.0, min(1.0, fr))),
                                   prog.set_text("%s  %s" % (titolo, testo[:60])), False)[-1])

        def worker():
            try:
                r, err = fn(avanza), None
            except Exception as ex:                  # noqa: BLE001
                r, err = None, str(ex)

            def fine():
                ctx["busy"] = False
                for b in bottoni_lavoro:
                    b.set_sensitive(True)
                prog.set_fraction(1.0 if err is None else 0.0)
                prog.set_text(_t("pr.done") if err is None else _t("pr.failed"))
                stato.set_text(err or (fine_ok(r) if fine_ok else ""))
                aggiorna()
                return False
            GLib.idle_add(fine)
        threading.Thread(target=worker, daemon=True).start()

    def on_rete(_w):
        e = serve_ente(True)
        if not e:
            return
        if not e.get("reti"):
            info_dialog(_t("pr.missing"), _t("pr.no_nets"), "warning", win); return

        def fn(avanza):
            r = rete.scansiona(e["reti"], avanza)
            model.salva_controlli(e, r)
            model.registra("presidio-controlli", ente=e.get("nome"), reti=e["reti"], dispositivi=r["dispositivi"])
            return r
        lavora(fn, _t("pr.running_net"), lambda r: _t("pr.net_done", n=r["dispositivi"]))

    def on_per(_w):
        e = serve_ente(True)
        if not e:
            return
        if not e.get("domini"):
            info_dialog(_t("pr.missing"), _t("pr.no_domains"), "warning", win); return
        lavora(lambda a: perimetro.controlla(e, a), _t("pr.per.running"),
               lambda r: _t("pr.per.done", n=r.get("novita", 0)) + (" " + _t("pr.per.first") if r.get("primo") else ""))

    def on_auto(w):
        e = ctx["ente"]
        if e and bool(e.get("perimetro_auto")) != w.get_active():
            e["perimetro_auto"] = w.get_active(); model.salva_ente(e)

    def on_sel(tv, det):
        m, it = tv.get_selection().get_selected()
        if not it:
            return
        k = m[it][m.get_n_columns() - 1]
        det.set_markup("<b>%s</b>\n%s" % (_esc(_t("pr.%s.t" % k)), _esc(_t("pr.%s.r" % k))))

    def on_csv(_w):
        e = serve_ente()
        if not e:
            return
        p = model.rapporti_dir(e) / ("controlli-%s.csv" % model.timestamp())
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([_t("pr.col.controllo"), _t("pr.col.esito"), _t("pr.col.dove"), _t("pr.col.misura")])
            for r in st1:
                w.writerow([r[0], re.sub("<[^>]+>", "", r[1]), r[2], r[3]])
        stato.set_text(_t("pr.saved") + ": " + str(p))

    def on_mod(_w):
        nuovo = dialogo_ente(win, ctx["ente"])
        if nuovo:
            ctx["ente"] = nuovo; aggiorna()

    def on_cambia(_w):
        r = dialogo_scegli(win)
        if r == "nuovo":
            nuovo = dialogo_ente(win)
            if nuovo:
                ctx["ente"] = nuovo
        elif r == "ok":
            ctx["ente"] = model.ente_corrente()
        ctx["inc"] = None
        aggiorna()

    def on_av(_w):
        e = serve_ente()
        if e and dialogo_autovalutazione(win, e):
            aggiorna()

    def on_inv(_w):
        e = serve_ente()
        if e:
            if not model.controlli(e).get("inventario"):
                info_dialog(_t("pr.inv.title"), _t("pr.inv.empty"), "info", win); return
            dialogo_inventario(win, e)

    def on_inc_new(_w):
        e = serve_ente()
        if e:
            inc = dialogo_incidente(win, e)
            if inc:
                aggiorna_incidenti(inc["id"])

    def on_inc_mod(_w):
        if ctx["inc"]:
            inc = dialogo_incidente(win, ctx["ente"], ctx["inc"])
            if inc:
                aggiorna_incidenti(inc["id"]); mostra_incidente()

    def on_bozza(_b, tipo):
        p = notifiche.bozza(ctx["ente"], ctx["inc"], tipo)
        stato.set_text(_t("pr.saved") + ": " + str(p))
        _apri_file(p)

    def on_inviato(_b, tipo):
        inc = ctx["inc"]
        inv = inc.setdefault("inviati", {})
        if inv.get(tipo):
            inv.pop(tipo)
        else:
            inv[tipo] = model.iso()
        model.salva_incidente(ctx["ente"], inc)
        model.registra("presidio-invio", ente=ctx["ente"].get("nome"), incidente=inc["id"], tipo=tipo,
                       inviato=bool(inv.get(tipo)))
        mostra_incidente()

    def on_viol(_w):
        inc = ctx["inc"]
        if not inc:
            return
        g = inc.get("gdpr", {})
        if not g.get("dati"):
            info_dialog(_t("pr.viol.title"), _t("pr.viol.no_data"), "info", win); return
        esito, garante, interessati = notifiche.valuta_gdpr(g)
        model.annota_violazione(ctx["ente"], {
            "incidente": inc["id"], "descrizione": inc.get("descrizione"), "rilevato": inc.get("rilevato"),
            "esito": esito, "garante": bool(inc.get("inviati", {}).get("garante")),
            "interessati_informati": interessati, "risposte": g, "misure": inc.get("misure", "")})
        stato.set_text(_t("pr.viol.added", id=inc["id"]))

    def on_cart(_w):
        e = ctx["ente"]
        if e:
            run_bg(["nxs-files", str(model.rapporti_dir(e))])

    def on_rep(_w):
        e = serve_ente()
        if not e:
            return

        def fatto(p):
            ctx["ultimo_rapporto"] = p
            lbl_rep.set_text(str(p))
            _apri_file(p)
            return _t("pr.saved") + ": " + str(p)
        lavora(lambda a: rapporto.genera(e), _t("pr.rep.gen"), fatto)

    def on_rep_apri(_w):
        e = ctx["ente"]
        if not e:
            return
        rap = sorted(model.rapporti_dir(e).glob("rapporto-*.html"))
        if not rap:
            info_dialog(_t("pr.rep.none"), _t("pr.rep.none_body"), "info", win); return
        _apri_file(rap[-1])

    b_mod.connect("clicked", on_mod)
    b_cambia.connect("clicked", on_cambia)
    b_rete.connect("clicked", on_rete)
    b_av.connect("clicked", on_av)
    b_inv.connect("clicked", on_inv)
    b_csv.connect("clicked", on_csv)
    b_dom.connect("clicked", on_mod)
    b_per.connect("clicked", on_per)
    auto.connect("toggled", on_auto)
    tv1.get_selection().connect("changed", lambda _s: on_sel(tv1, det1))
    tv2.get_selection().connect("changed", lambda _s: on_sel(tv2, det2))
    combo_inc.connect("changed", mostra_incidente)
    b_inc_new.connect("clicked", on_inc_new)
    b_inc_mod.connect("clicked", on_inc_mod)
    b_viol.connect("clicked", on_viol)
    b_reg.connect("clicked", lambda _w: ctx["ente"] and dialogo_violazioni(win, ctx["ente"]))
    b_cart3.connect("clicked", on_cart)
    b_rep.connect("clicked", on_rep)
    b_rep_apri.connect("clicked", on_rep_apri)
    b_cart.connect("clicked", on_cart)

    win.show_all()
    aggiorna()
    if not ctx["ente"]:
        GLib.idle_add(lambda: (serve_ente(), False)[-1])
    return win


def main():
    w = open_presidio()
    w.connect("destroy", Gtk.main_quit)
    Gtk.main()
