# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Casi forensi certificabili - parti dell'interfaccia GTK3.

- `dialogo_nuovo`: «Nuovo caso» con la scelta del tipo (certificabile o di
  lavoro) FATTA ALL'APERTURA, mai dopo;
- `fascia`: stato del caso in cima alla finestra;
- `pagina`: scheda «Certificazione» (catena, sigilli, consegne, marche,
  verbale, pacchetto) o, per i casi di lavoro, il passaggio a un nuovo caso
  certificabile collegato.
La logica sta in nxs_case.certifica.
"""
from __future__ import annotations

import os
import threading

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Pango  # noqa: E402

from nxs_cc.common import icon_button, info_dialog, have, run_bg
from nxs_case import certifica, model

try:
    from nxs_i18n import t as _t
except Exception:                # noqa: BLE001
    def _t(key, **kw):
        return key


def _lab(testo, classe="nxs-val", wrap=True):
    l = Gtk.Label(label=testo)
    l.set_xalign(0)
    l.set_line_wrap(wrap)
    l.get_style_context().add_class(classe)
    return l


def _apri(percorso):
    if have("nxs-browser"):
        run_bg(["nxs-browser", "file://" + percorso])
    else:
        import webbrowser
        webbrowser.open("file://" + percorso)


# ---------------------------------------------------------------------------
def dialogo_nuovo(win, solo_cert=False, titolo=None, nome=""):
    """Dialogo «Nuovo caso». Ritorna dict(nome, operatore, riferimento,
    note, certificabile, qualifica, luogo, presenti, tsa) o None."""
    d = Gtk.Dialog(title=titolo or _t("cs.new_case"), transient_for=win, modal=True)
    d.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("v.create"), Gtk.ResponseType.OK)
    box = d.get_content_area()
    box.set_spacing(6); box.set_margin_top(10); box.set_margin_bottom(10)
    box.set_margin_start(12); box.set_margin_end(12)
    grid = Gtk.Grid(column_spacing=10, row_spacing=6)
    campi = {}
    righe = (("nome", _t("cs.f_name"), _t("cs.ph_name")),
             ("operatore", _t("cs.f_operator"), _t("cs.ph_operator")),
             ("riferimento", _t("cs.f_reference"), _t("cs.ph_reference")),
             ("qualifica", _t("cs.cert.f_role"), _t("cs.cert.ph_role")),
             ("luogo", _t("cs.cert.f_place"), _t("cs.cert.ph_place")),
             ("presenti", _t("cs.cert.f_present"), _t("cs.cert.ph_present")))
    for i, (k, etich, ph) in enumerate(righe):
        grid.attach(_lab(etich, "nxs-key", wrap=False), 0, i, 1, 1)
        e = Gtk.Entry(); e.set_placeholder_text(ph); e.set_hexpand(True)
        grid.attach(e, 1, i, 1, 1)
        campi[k] = e
    campi["nome"].set_text(nome)
    box.pack_start(grid, False, False, 0)

    box.pack_start(_lab(_t("cs.cert.type"), "nxs-card-title"), False, False, 4)
    r_cert = Gtk.RadioButton.new_with_label(None, _t("cs.cert.type_cert"))
    r_lav = Gtk.RadioButton.new_with_label_from_widget(r_cert, _t("cs.cert.type_work"))
    box.pack_start(r_cert, False, False, 0)
    box.pack_start(_lab("   " + _t("cs.cert.type_cert_d")), False, False, 0)
    if not solo_cert:
        box.pack_start(r_lav, False, False, 0)
        box.pack_start(_lab("   " + _t("cs.cert.type_work_d")), False, False, 0)
    ck_tsa = Gtk.CheckButton(label=_t("cs.cert.tsa"))
    ck_tsa.set_active(True)
    box.pack_start(ck_tsa, False, False, 4)
    box.pack_start(_lab(_t("cs.cert.tsa_d")), False, False, 0)
    box.pack_start(_lab(_t("cs.cert.doubt"), "nxs-warn"), False, False, 4)
    r_cert.connect("toggled", lambda b: ck_tsa.set_sensitive(b.get_active()))

    box.pack_start(_lab(_t("cs.initial_notes"), "nxs-key", wrap=False), False, False, 0)
    tvn = Gtk.TextView(); tvn.set_wrap_mode(Gtk.WrapMode.WORD)
    scd = Gtk.ScrolledWindow(); scd.set_size_request(-1, 60); scd.add(tvn)
    box.pack_start(scd, True, True, 0)
    d.show_all()
    while True:
        if d.run() != Gtk.ResponseType.OK:
            d.destroy()
            return None
        v = {k: e.get_text().strip() for k, e in campi.items()}
        if v["nome"] and v["operatore"]:
            break
        info_dialog(_t("cs.missing_data"), _t("cs.missing_data_body"), "warning", d)
    b = tvn.get_buffer()
    v["note"] = b.get_text(b.get_start_iter(), b.get_end_iter(), True)
    v["certificabile"] = solo_cert or r_cert.get_active()
    v["tsa"] = v["certificabile"] and ck_tsa.get_active()
    d.destroy()
    return v


def crea_da_dialogo(v, base=None):
    return model.Caso.crea(base or model.BASE_DEFAULT, v["nome"], v["operatore"], v["riferimento"],
                           v["note"], certificabile=v["certificabile"], qualifica=v["qualifica"],
                           luogo=v["luogo"], presenti=v["presenti"], tsa=v["tsa"])


# ---------------------------------------------------------------------------
def fascia(ctx):
    """Fascia di stato. Ritorna (widget, aggiorna)."""
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    box.set_margin_top(6)
    lbl = _lab("", "nxs-key")
    lbl.set_hexpand(True)
    box.pack_start(lbl, True, True, 0)

    def aggiorna():
        c = ctx.get("caso")
        if c is None:
            box.hide()
            return
        box.show()
        cfg = c.meta.get("certificabile")
        if cfg:
            att = len(certifica.in_attesa(c))
            lbl.set_text(_t("cs.cert.band_on", dal=cfg.get("dal", "-"), op=c.meta.get("operatore", "-"),
                            chiave=cfg.get("chiave", "-"))
                         + ("   " + _t("cs.cert.band_wait", n=att) if att else ""))
        else:
            lbl.set_text(_t("cs.cert.band_work"))
    return box, aggiorna


# ---------------------------------------------------------------------------
def pagina(ctx, win, stato, serve_caso, apri_caso):
    """Scheda «Certificazione». `apri_caso(caso)` mostra un caso nella
    finestra (per il caso collegato). Ritorna (pagina, aggiorna)."""
    pg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    pg.set_margin_top(10); pg.set_margin_start(6); pg.set_margin_end(6)

    # --- caso di lavoro: solo il passaggio a un caso certificabile ---------
    lav = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    lav.pack_start(_lab(_t("cs.cert.work_intro")), False, False, 0)
    b_coll = icon_button(_t("cs.cert.linked"), "emblem-documents-symbolic", primary=True)
    rb = Gtk.Box(); rb.pack_start(b_coll, False, False, 0)
    lav.pack_start(rb, False, False, 0)
    lav.pack_start(_lab(_t("cs.cert.linked_note"), "nxs-warn"), False, False, 0)
    pg.pack_start(lav, False, False, 0)

    # --- caso certificabile -------------------------------------------------
    cer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    cer.pack_start(_lab(_t("cs.cert.intro")), False, False, 0)
    # n, ora, azione, impronte/file, marca, stato
    store = Gtk.ListStore(str, str, str, str, str, str)
    tv = Gtk.TreeView(model=store)
    for i, k in enumerate(("cs.cert.col_n", "cs.col_when", "cs.col_action", "cs.cert.col_files",
                           "cs.cert.col_mark", "cs.cert.col_state")):
        r = Gtk.CellRendererText()
        r.set_property("ellipsize", Pango.EllipsizeMode.END)
        col = Gtk.TreeViewColumn(_t(k), r, text=i)
        col.set_resizable(True)
        if i == 2:
            col.set_expand(True)
        tv.append_column(col)
    sc = Gtk.ScrolledWindow(); sc.set_size_request(-1, 210); sc.add(tv)
    cer.pack_start(sc, True, True, 0)
    esito = _lab("")
    cer.pack_start(esito, False, False, 0)

    r1 = Gtk.Box(spacing=6)
    b_ver = icon_button(_t("cs.cert.verify"), "security-high-symbolic", primary=True)
    b_sig = icon_button(_t("cs.cert.seal"), "camera-photo-symbolic")
    b_con = icon_button(_t("cs.cert.handover"), "mail-send-symbolic")
    b_all = icon_button(_t("cs.cert.attach"), "mail-attachment-symbolic")
    for b in (b_ver, b_sig, b_con, b_all):
        r1.pack_start(b, False, False, 0)
    cer.pack_start(r1, False, False, 0)
    r2 = Gtk.Box(spacing=6)
    b_tsa = icon_button(_t("cs.cert.marks"), "appointment-soon-symbolic")
    b_vb = icon_button(_t("cs.cert.record"), "document-print-symbolic")
    b_pk = icon_button(_t("cs.cert.package"), "package-x-generic-symbolic", primary=True)
    for b in (b_tsa, b_vb, b_pk):
        r2.pack_start(b, False, False, 0)
    cer.pack_start(r2, False, False, 0)
    cer.pack_start(_lab(_t("cs.cert.legal"), "nxs-key"), False, False, 0)
    pg.pack_start(cer, True, True, 0)

    def aggiorna():
        c = ctx.get("caso")
        cert = bool(c and certifica.attivo(c))
        for w, vis in ((lav, bool(c) and not cert), (cer, cert)):
            if vis:
                w.show_all()
            else:
                w.hide()
        store.clear()
        if not cert:
            return
        attesa = set(certifica.in_attesa(c))
        tsa = (c.meta.get("certificabile") or {}).get("tsa")
        for v in certifica.voci(c):
            marca = (_t("cs.cert.mark_wait") if v["n"] in attesa
                     else (_t("cs.cert.mark_ok") if tsa else "—"))
            files = ", ".join(f["nome"].rsplit("/", 1)[-1] for f in v.get("file", [])) or "—"
            store.append([str(v["n"]), v["utc"], "%s  %s" % (v["azione"], v["dettagli"][:160]),
                          files, marca, _t("cs.cert.signed") if v.get("firma") else _t("cs.cert.unsigned")])

    # --- azioni ---------------------------------------------------------------
    def in_fondo(fn, poi):
        def w():
            try:
                r = fn()
            except Exception as e:                      # noqa: BLE001
                r = e
            GLib.idle_add(lambda: (poi(r), aggiorna(), _agg_fascia(), False)[-1])
        threading.Thread(target=w, daemon=True).start()

    def _agg_fascia():
        for f in ctx.get("aggiorna", ()):
            try:
                f()
            except Exception:                           # noqa: BLE001
                pass

    def on_ver(_b):
        if not serve_caso():
            return
        esito.set_text(_t("cs.cert.verifying"))

        def poi(v):
            if isinstance(v, Exception):
                esito.set_text(str(v)); return
            if v["ok"]:
                t = _t("cs.cert.ok", n=v["voci"])
            else:
                t = _t("cs.cert.ko", n=len(v["problemi"])) + "\n" + "\n".join(
                    "• %s: %s" % (n or "-", txt) for n, _k, txt in v["problemi"][:12])
            if v["attesa"]:
                t += "\n" + _t("cs.cert.band_wait", n=len(v["attesa"]))
            esito.set_text(t)
        in_fondo(lambda: certifica.verifica(ctx["caso"]), poi)

    def _campi(titolo, righe, con_file=False):
        d = Gtk.Dialog(title=titolo, transient_for=win, modal=True)
        d.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("cs.cert.register"), Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_margin_top(10); box.set_margin_start(12); box.set_margin_end(12); box.set_margin_bottom(10)
        g = Gtk.Grid(column_spacing=10, row_spacing=6)
        en = {}
        for i, (k, etich, val) in enumerate(righe):
            g.attach(_lab(etich, "nxs-key", wrap=False), 0, i, 1, 1)
            e = Gtk.Entry(); e.set_text(val); e.set_hexpand(True)
            g.attach(e, 1, i, 1, 1)
            en[k] = e
        box.pack_start(g, False, False, 0)
        fc = None
        if con_file:
            fc = Gtk.FileChooserButton(title=_t("cs.cert.photos"))
            fc.set_action(Gtk.FileChooserAction.OPEN)
            box.pack_start(_lab(_t("cs.cert.photos"), "nxs-key", wrap=False), False, False, 4)
            box.pack_start(fc, False, False, 0)
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        v = {k: e.get_text().strip() for k, e in en.items()}
        f = fc.get_filenames() if (fc and ok) else []
        d.destroy()
        return (v, f) if ok else (None, [])

    def on_sig(_b):
        if not serve_caso():
            return
        v, foto = _campi(_t("cs.cert.seal"), (("rep", _t("cs.cert.f_item"), ""),
                                              ("num", _t("cs.cert.f_seal"), ""),
                                              ("note", _t("cs.cert.f_notes"), "")), con_file=True)
        if v and v["rep"] and v["num"]:
            in_fondo(lambda: certifica.sigillo(ctx["caso"], v["rep"], v["num"], foto, v["note"]),
                     lambda r: stato.set_text(_t("cs.cert.done") if not isinstance(r, Exception) else str(r)))

    def on_con(_b):
        if not serve_caso():
            return
        v, _f = _campi(_t("cs.cert.handover"), (("da", _t("cs.cert.f_from"), ctx["caso"].meta.get("operatore", "")),
                                                ("a", _t("cs.cert.f_to"), ""),
                                                ("rep", _t("cs.cert.f_items"), ""),
                                                ("mot", _t("cs.cert.f_reason"), "")))
        if v and v["a"] and v["rep"]:
            reperti = [x.strip() for x in v["rep"].split(";") if x.strip()]

            def poi(r):
                if isinstance(r, Exception):
                    stato.set_text(str(r)); return
                stato.set_text(_t("cs.cert.done"))
                _apri(r)
            in_fondo(lambda: certifica.consegna(ctx["caso"], v["da"], v["a"], reperti, v["mot"]), poi)

    def on_all(_b):
        if not serve_caso():
            return
        dlg = Gtk.FileChooserDialog(title=_t("cs.cert.attach"), parent=win, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("cs.cert.register"), Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK:
            p = dlg.get_filename()
            dlg.destroy()
            in_fondo(lambda: certifica.allega(ctx["caso"], p),
                     lambda r: stato.set_text(_t("cs.cert.done") if not isinstance(r, Exception) else str(r)))
        else:
            dlg.destroy()

    def on_tsa(_b):
        if not serve_caso():
            return
        esito.set_text(_t("cs.cert.marking"))

        def poi(r):
            if isinstance(r, Exception):
                esito.set_text(str(r)); return
            fatte, resto, err = r
            esito.set_text(_t("cs.cert.marked", n=fatte, resto=resto) + (("\n" + err) if err else ""))
        in_fondo(lambda: certifica.aggiungi_marche(ctx["caso"]), poi)

    def on_vb(_b):
        if not serve_caso():
            return
        from nxs_case import verbale

        def poi(r):
            if isinstance(r, Exception):
                stato.set_text(str(r)); return
            ctx["caso"].registra("VERBALE GENERATO", os.path.basename(r), file=[r])
            _apri(r)
        in_fondo(lambda: verbale.salva(ctx["caso"]), poi)

    def on_pk(_b):
        if not serve_caso():
            return
        esito.set_text(_t("cs.cert.packing"))

        def poi(r):
            if isinstance(r, Exception):
                esito.set_text(str(r)); return
            dest, esclusi = r
            esito.set_text(_t("cs.cert.packed", file=dest)
                           + (("\n" + _t("cs.cert.excluded", n=len(esclusi))) if esclusi else ""))
            run_bg(["nxs-files", os.path.dirname(dest)])
        in_fondo(lambda: certifica.pacchetto(ctx["caso"]), poi)

    def on_coll(_b):
        if not serve_caso():
            return
        lavoro = ctx["caso"]
        v = dialogo_nuovo(win, solo_cert=True, titolo=_t("cs.cert.linked"),
                          nome=lavoro.meta.get("nome", "") + " (cert.)")
        if not v:
            return
        base = os.path.dirname(lavoro.dir)

        def poi(r):
            if isinstance(r, Exception):
                stato.set_text(str(r)); return
            apri_caso(r)
            stato.set_text(_t("cs.cert.linked_done"))
        in_fondo(lambda: certifica.collegato(lavoro, base, v["nome"], v["operatore"], v["riferimento"],
                                             qualifica=v["qualifica"], luogo=v["luogo"],
                                             presenti=v["presenti"], tsa=v["tsa"]), poi)

    b_ver.connect("clicked", on_ver)
    b_sig.connect("clicked", on_sig)
    b_con.connect("clicked", on_con)
    b_all.connect("clicked", on_all)
    b_tsa.connect("clicked", on_tsa)
    b_vb.connect("clicked", on_vb)
    b_pk.connect("clicked", on_pk)
    b_coll.connect("clicked", on_coll)
    return pg, aggiorna
