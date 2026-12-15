# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Centro di Controllo -> "Purple team".

Quattro fasi (Scegli, Attacca, Verifica, Esito) in un Gtk.Notebook. Attacco e
difesa nello stesso esercizio: si provano le tecniche scelte (nxs_purple.esegui),
si verifica il rilevamento (nxs_purple.verifica) e si ottiene la copertura con
le regole mancanti (nxs_purple.rapporto). Solo GTK3 qui; la logica sta nei
moduli nxs_purple.*
"""
from __future__ import annotations

import os
import subprocess

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib  # noqa: E402

from nxs_cc.common import panel_window  # noqa: E402
from nxs_purple import model as M, esegui as E, verifica as V, rapporto as R  # noqa: E402

try:
    from nxs_i18n import t as _t, current_lang as _lingua
except Exception:                                       # noqa: BLE001
    def _t(key, **kw):
        return key

    def _lingua():
        return "it"

# campi dei bersagli: chiave -> chiave i18n
CAMPI = ("rete", "host", "dominio", "dns", "utente", "pwd1", "adm_u", "adm_p")


def _lab(testo="", classe="nxs-val"):
    l = Gtk.Label(label=testo)
    l.set_xalign(0)
    l.set_line_wrap(True)
    l.get_style_context().add_class(classe)
    return l


def _nome_tec(tid):
    n = _t("pu.tec.%s" % tid)
    return n if n != "pu.tec.%s" % tid else tid


def open_purple(_btn=None):
    win, body = panel_window(_t("cc.t.purple"), 1000, 740)

    # pratica / perimetro
    try:
        from nxs_pratiche import corrente as _pc
        _e = _pc.etichetta()
        pl = _lab(_t("pt.in_use", e=_e) if _e else _t("pt.free"), "nxs-card-title")
        body.pack_start(pl, False, False, 0)
    except Exception:                                   # noqa: BLE001
        pass

    nb = Gtk.Notebook()
    body.pack_start(nb, True, True, 0)

    cfg = M.config()
    sel = set(cfg.get("scelte", []))
    bers = dict(cfg.get("bersagli", {}))

    # ============================= FASE 1: SCEGLI =============================
    p1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p1.set_border_width(10)
    p1.pack_start(_lab(_t("pu.ui.pick_intro")), False, False, 0)
    cont1 = Gtk.Box(spacing=12)
    p1.pack_start(cont1, True, True, 0)

    # sinistra: elenco tecniche per tattica, con spunta
    sx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    sxsw = Gtk.ScrolledWindow()
    sxsw.set_min_content_width(300)
    sxsw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sxsw.add(sx)
    cont1.pack_start(sxsw, False, False, 0)

    dx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    cont1.pack_start(dx, True, True, 0)

    conteggio = _lab("", "nxs-key")
    p1.pack_start(conteggio, False, False, 0)

    scelta_corr = {"tid": None}
    checks = {}

    def agg_conteggio():
        conteggio.set_text(_t("pu.ui.sel_count", n=len(sel), tot=len(M.CATALOGO)))

    def mostra_tecnica(tid):
        scelta_corr["tid"] = tid
        for c in dx.get_children():
            dx.remove(c)
        t = M.tecnica(tid)
        if not t:
            return
        tit = _lab("%s · %s" % (_nome_tec(tid), t["att"]), "nxs-card-title")
        dx.pack_start(tit, False, False, 0)
        d = _t("pu.d.%s" % tid)
        if d != "pu.d.%s" % tid:
            dx.pack_start(_lab(d), False, False, 0)
        # attacco
        dx.pack_start(_lab(_t("pu.ui.attack"), "nxs-key"), False, False, 0)
        tool, argv = M.comando(tid, bers)
        cmdtxt = tool + " " + " ".join(argv if argv else t["cmd"])
        pre = Gtk.Label(label=cmdtxt)
        pre.set_xalign(0)
        pre.set_line_wrap(True)
        pre.set_selectable(True)
        pre.get_style_context().add_class("nxs-mono")
        dx.pack_start(pre, False, False, 0)
        manca = M.manca_per(tid, bers)
        if manca:
            dx.pack_start(_lab(_t("pu.tg.need", campi=", ".join(_t("pu.tg." + m) for m in manca)),
                               "nxs-warn"), False, False, 0)
        # difesa
        dx.pack_start(_lab(_t("pu.ui.detect"), "nxs-key"), False, False, 0)
        for etich, regole in (("pu.ui.r_net", t["suricata"]),
                              ("pu.ui.r_lin", [r for r in t["sigma"] if "Linux" in r or "SSH" in r or "Login" in r]),
                              ("pu.ui.r_win", t["sigma"])):
            if regole:
                dx.pack_start(_lab("%s: %s" % (_t(etich), "; ".join(regole))), False, False, 0)
        dx.pack_start(_lab(_t("pu.ui.rules_note")), False, False, 0)

    def on_check(btn, tid):
        if btn.get_active():
            sel.add(tid)
        else:
            sel.discard(tid)
        cfg["scelte"] = [t["id"] for t in M.CATALOGO if t["id"] in sel]
        M.salva_config(cfg)
        agg_conteggio()

    pt = M.per_tattica()
    for tac in M.TATTICHE:
        sx.pack_start(_lab(_t("pu.tac." + tac).upper(), "nxs-key"), False, False, 4)
        for t in pt.get(tac, []):
            row = Gtk.Box(spacing=6)
            ck = Gtk.CheckButton()
            ck.set_active(t["id"] in sel)
            ck.connect("toggled", on_check, t["id"])
            checks[t["id"]] = ck
            row.pack_start(ck, False, False, 0)
            b = Gtk.Button(label="%s" % _nome_tec(t["id"]))
            b.set_relief(Gtk.ReliefStyle.NONE)
            b.set_tooltip_text(t["att"])
            b.connect("clicked", lambda _b, x=t["id"]: mostra_tecnica(x))
            b.get_child().set_xalign(0)
            row.pack_start(b, True, True, 0)
            sx.pack_start(row, False, False, 0)

    # bersagli (riquadro a comparsa in fondo alla fase 1)
    exp = Gtk.Expander(label=_t("pu.tg.title"))
    grid = Gtk.Grid(column_spacing=8, row_spacing=6)
    entrate = {}
    for i, k in enumerate(CAMPI):
        grid.attach(_lab(_t("pu.tg." + k), "nxs-key"), 0, i, 1, 1)
        en = Gtk.Entry()
        en.set_text(bers.get(k, ""))
        if k in ("adm_p", "pwd1"):
            en.set_visibility(False)
        entrate[k] = en
        grid.attach(en, 1, i, 1, 1)
    b_tg = Gtk.Button(label=_t("pu.tg.save"))
    grid.attach(b_tg, 1, len(CAMPI), 1, 1)
    exp.add(grid)
    p1.pack_start(exp, False, False, 0)

    def salva_bersagli(*_a):
        for k, en in entrate.items():
            v = en.get_text().strip()
            if v:
                bers[k] = v
            else:
                bers.pop(k, None)
        cfg["bersagli"] = bers
        M.salva_config(cfg)
        if scelta_corr["tid"]:
            mostra_tecnica(scelta_corr["tid"])
    b_tg.connect("clicked", salva_bersagli)

    riga1 = Gtk.Box(spacing=8)
    b_next1 = Gtk.Button(label=_t("pu.ui.next_attack"))
    b_next1.get_style_context().add_class("suggested-action")
    b_next1.connect("clicked", lambda *_a: nb.set_current_page(1))
    riga1.pack_end(b_next1, False, False, 0)
    p1.pack_start(riga1, False, False, 0)

    nb.append_page(p1, Gtk.Label(label="1 · " + _t("pu.fase.scegli")))

    # ============================= FASE 2: ATTACCA ===========================
    p2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p2.set_border_width(10)
    p2.pack_start(_lab(_t("pu.at.intro")), False, False, 0)
    # tecnica, bersaglio, inizio, fine, stato, id
    store2 = Gtk.ListStore(str, str, str, str, str, str)
    tv2 = Gtk.TreeView(model=store2)
    for i, k in enumerate(("pu.at.col.tec", "pu.at.col.target", "pu.at.col.start",
                           "pu.at.col.end", "pu.at.col.state")):
        col = Gtk.TreeViewColumn(_t(k), Gtk.CellRendererText(), text=i)
        col.set_resizable(True)
        if i == 0:
            col.set_expand(True)
        tv2.append_column(col)
    sw2 = Gtk.ScrolledWindow()
    sw2.set_min_content_height(230)
    sw2.add(tv2)
    p2.pack_start(sw2, True, True, 0)

    log2 = Gtk.TextView()
    log2.set_editable(False)
    log2.set_monospace(True)
    log2.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    swlog = Gtk.ScrolledWindow()
    swlog.set_min_content_height(110)
    swlog.add(log2)
    p2.pack_start(swlog, False, False, 0)

    stato_run = {"seq": None, "prova": None}

    def log(testo):
        def _ins():
            b = log2.get_buffer()
            b.insert(b.get_end_iter(), testo)
            log2.scroll_to_iter(b.get_end_iter(), 0, False, 0, 0)
        GLib.idle_add(_ins)

    def _bers_tec(tid):
        t = M.tecnica(tid)
        key = t["needs"][0] if t and t["needs"] else "host"
        return bers.get(key, "—")

    def ricarica2(*_a):
        store2.clear()
        s = M.stato()["prove"]
        for tid in cfg.get("scelte", []):
            pv = s.get(tid, {})
            es = pv.get("esito") or ""
            smap = {"fatta": "pu.at.s.done", "finita": "pu.at.s.done",
                    "bloccata": "pu.at.s.blocked", "saltata": "pu.at.s.skip",
                    "fermata": "pu.at.s.skip"}
            stxt = _t(smap[es]) if es in smap else (_t("pu.at.s.run") if pv.get("inizio") and not pv.get("fine") else _t("pu.at.s.wait"))
            store2.append([_nome_tec(tid) + " · " + M.tecnica(tid)["att"], _bers_tec(tid),
                           pv.get("inizio", ""), pv.get("fine", ""), stxt, tid])

    def _sel2():
        mod, it = tv2.get_selection().get_selected()
        return mod[it][5] if it else (cfg.get("scelte", [None])[0] if cfg.get("scelte") else None)

    def una(*_a):
        tid = _sel2()
        if not tid:
            return
        pv = E.Prova(tid, bers, su_riga=log,
                     su_fine=lambda *_a: GLib.idle_add(ricarica2))
        stato_run["prova"] = pv
        pv.avvia()
        GLib.timeout_add(600, ricarica2)

    def sequenza(*_a):
        ids = cfg.get("scelte", [])
        if not ids:
            return
        sq = E.Sequenza(ids, bers, su_riga=log,
                        su_tecnica=lambda *_a: GLib.idle_add(ricarica2),
                        su_fine=lambda: GLib.idle_add(ricarica2))
        stato_run["seq"] = sq
        sq.avvia()
        GLib.timeout_add(800, ricarica2)

    def ferma(*_a):
        if stato_run["seq"]:
            stato_run["seq"].ferma()
        if stato_run["prova"]:
            stato_run["prova"].ferma()

    riga2 = Gtk.Box(spacing=8)
    b_una = Gtk.Button(label=_t("pu.at.one"))
    b_seq = Gtk.Button(label=_t("pu.at.seq"))
    b_seq.get_style_context().add_class("suggested-action")
    b_stop = Gtk.Button(label=_t("pu.at.stop"))
    b_stop.get_style_context().add_class("destructive-action")
    b_una.connect("clicked", una)
    b_seq.connect("clicked", sequenza)
    b_stop.connect("clicked", ferma)
    for b in (b_una, b_seq, b_stop):
        riga2.pack_start(b, False, False, 0)
    b_next2 = Gtk.Button(label=_t("pu.at.next"))
    b_next2.connect("clicked", lambda *_a: (nb.set_current_page(2)))
    riga2.pack_end(b_next2, False, False, 0)
    p2.pack_start(riga2, False, False, 0)
    p2.pack_start(_lab(_t("pu.at.seq_note")), False, False, 0)

    nb.append_page(p2, Gtk.Label(label="2 · " + _t("pu.fase.attacca")))

    # ============================= FASE 3: VERIFICA ==========================
    p3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p3.set_border_width(10)
    p3.pack_start(_lab(_t("pu.v.intro")), False, False, 0)

    opzioni = Gtk.Box(spacing=10, homogeneous=True)
    # a) rete
    ca = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    ca.pack_start(_lab(_t("pu.v.a.title"), "nxs-card-title"), False, False, 0)
    ca.pack_start(_lab(_t("pu.v.a.desc")), False, False, 0)
    b_listen = Gtk.Button(label=_t("pu.v.a.listen"))
    b_net = Gtk.Button(label=_t("pu.v.a.run"))
    ca.pack_start(b_listen, False, False, 0)
    ca.pack_start(b_net, False, False, 0)
    # b) registri
    cb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    cb.pack_start(_lab(_t("pu.v.b.title"), "nxs-card-title"), False, False, 0)
    cb.pack_start(_lab(_t("pu.v.b.desc")), False, False, 0)
    b_logs = Gtk.Button(label=_t("pu.v.b.run"))
    cb.pack_start(b_logs, False, False, 0)
    # c) manuale / SOC
    cc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    cc.pack_start(_lab(_t("pu.v.c.title"), "nxs-card-title"), False, False, 0)
    cc.pack_start(_lab(_t("pu.v.c.desc")), False, False, 0)
    cc.pack_start(_lab(_t("pu.v.ccr"), "nxs-warn"), False, False, 0)
    for c in (ca, cb, cc):
        fr = Gtk.Frame()
        fr.add(c)
        opzioni.pack_start(fr, True, True, 0)
    p3.pack_start(opzioni, False, False, 0)

    p3.pack_start(_lab(_t("pu.v.table"), "nxs-key"), False, False, 0)
    # tecnica, esito, dopo, regola/nota, id
    store3 = Gtk.ListStore(str, str, str, str, str)
    tv3 = Gtk.TreeView(model=store3)
    for i, k in enumerate(("pu.rep.col.tec", "pu.rep.col.res", "pu.rep.col.when", "pu.rep.col.rule")):
        col = Gtk.TreeViewColumn(_t(k), Gtk.CellRendererText(), text=i)
        col.set_resizable(True)
        tv3.append_column(col)
    sw3 = Gtk.ScrolledWindow()
    sw3.set_min_content_height(200)
    sw3.add(tv3)
    p3.pack_start(sw3, True, True, 0)

    def ricarica3(*_a):
        store3.clear()
        ver = M.stato().get("verifiche", {})
        for tid in cfg.get("scelte", []):
            v = ver.get(tid, {})
            es = v.get("esito")
            et = _t("pu.res.%s" % es) if es in ("ok", "parziale", "no") else _t("pu.res.none")
            dopo = ("%s s" % v["dopo_s"]) if isinstance(v.get("dopo_s"), (int, float)) else "—"
            store3.append([_nome_tec(tid), et, dopo, v.get("regola") or v.get("nota") or "—", tid])

    manu = Gtk.Box(spacing=6)
    nota3 = Gtk.Entry()
    nota3.set_placeholder_text(_t("pu.v.note_ph"))
    manu.pack_start(_lab(_t("pu.v.mark"), "nxs-key"), False, False, 0)

    def _sel3():
        mod, it = tv3.get_selection().get_selected()
        return mod[it][4] if it else None

    def segna_man(esito):
        tid = _sel3()
        if not tid:
            return
        V.segna_manuale(tid, esito, nota3.get_text().strip())
        ricarica3()

    for es, k in (("ok", "pu.res.ok"), ("parziale", "pu.res.parziale"), ("no", "pu.res.no")):
        b = Gtk.Button(label=_t(k))
        b.connect("clicked", lambda _b, x=es: segna_man(x))
        manu.pack_start(b, False, False, 0)
    manu.pack_start(nota3, True, True, 0)
    p3.pack_start(manu, False, False, 0)

    def ver_rete(*_a):
        V.verifica_rete(log=log)
        ricarica3()

    def listen(*_a):
        V.avvia_suricata(log=log)

    def scegli_logs(*_a):
        dlg = Gtk.FileChooserDialog(title=_t("pu.v.b.run"), parent=win,
                                    action=Gtk.FileChooserAction.SELECT_FOLDER)
        dlg.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK:
            perc = dlg.get_filename()
            dlg.destroy()
            V.verifica_registri(perc, log=log)
            ricarica3()
        else:
            dlg.destroy()

    b_listen.connect("clicked", listen)
    b_net.connect("clicked", ver_rete)
    b_logs.connect("clicked", scegli_logs)

    riga3 = Gtk.Box(spacing=8)
    b_next3 = Gtk.Button(label=_t("pu.v.next"))
    b_next3.get_style_context().add_class("suggested-action")
    b_next3.connect("clicked", lambda *_a: (aggiorna4(), nb.set_current_page(3)))
    riga3.pack_end(b_next3, False, False, 0)
    p3.pack_start(riga3, False, False, 0)

    nb.append_page(p3, Gtk.Label(label="3 · " + _t("pu.fase.verifica")))

    # ============================= FASE 4: ESITO =============================
    p4 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p4.set_border_width(10)
    riepilogo = _lab("", "nxs-card-title")
    p4.pack_start(riepilogo, False, False, 0)
    mancanti = _lab("")
    p4.pack_start(_lab(_t("pu.rep.missing"), "nxs-key"), False, False, 0)
    p4.pack_start(mancanti, False, False, 0)
    esito4 = _lab("")
    p4.pack_start(esito4, False, False, 0)
    p4.pack_start(_lab(_t("pu.r.motto")), False, False, 0)

    def aggiorna4(*_a):
        cov = M.copertura()
        txt = _t("pu.rep.summary", ok=cov["ok"], mez=cov["parziale"], no=cov["no"], perc=cov["perc"])
        if cov["tempo_medio_s"] is not None:
            txt += "  " + _t("pu.rep.avg", s=cov["tempo_medio_s"])
        riepilogo.set_text(txt)
        righe = []
        for m in cov["mancanti"]:
            reg = m["sigma"] + m["suricata"]
            righe.append("• %s (%s) → %s" % (_nome_tec(m["id"]), m["att"], "; ".join(reg) or "—"))
        mancanti.set_text("\n".join(righe) or "—")

    def esporta(*_a):
        d = R.esporta_regole()
        esito4.set_text(_t("pu.r.exported", file=d) if d else "—")

    def genera_cap(*_a):
        try:
            dest = R.salva(_lingua() if callable(_lingua) else "it")
        except Exception as ex:                          # noqa: BLE001
            esito4.set_text(str(ex))
            return
        esito4.set_text(_t("pu.r.saved", file=dest))
        try:
            subprocess.Popen(["nxs-browser", "file://" + dest], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def apri_rel(*_a):
        try:
            __import__("nxs_cc.relazione_view", fromlist=["x"]).open_relazione()
        except Exception as ex:                          # noqa: BLE001
            esito4.set_text(str(ex))

    riga4 = Gtk.Box(spacing=8)
    b_exp = Gtk.Button(label=_t("pu.r.export"))
    b_gen = Gtk.Button(label=_t("pu.r.gen"))
    b_gen.get_style_context().add_class("suggested-action")
    b_rel = Gtk.Button(label=_t("pu.r.open_rel"))
    b_exp.connect("clicked", esporta)
    b_gen.connect("clicked", genera_cap)
    b_rel.connect("clicked", apri_rel)
    for b in (b_exp, b_gen, b_rel):
        riga4.pack_start(b, False, False, 0)
    p4.pack_start(riga4, False, False, 0)

    nb.append_page(p4, Gtk.Label(label="4 · " + _t("pu.fase.esito")))

    def cambio_pagina(_nb, _pg, n):
        if n == 1:
            ricarica2()
        elif n == 2:
            ricarica3()
        elif n == 3:
            aggiorna4()
    nb.connect("switch-page", cambio_pagina)

    agg_conteggio()
    if cfg.get("scelte"):
        mostra_tecnica(cfg["scelte"][0])

    try:
        from nxs_cc import guida
        FASI = {0: "scegli", 1: "attacca", 2: "verifica", 3: "esito"}
        guida.pulsante(win, "purple", lambda: FASI.get(nb.get_current_page(), "inizio"))
    except Exception:                                   # noqa: BLE001
        pass
    win.show_all()
    return win
