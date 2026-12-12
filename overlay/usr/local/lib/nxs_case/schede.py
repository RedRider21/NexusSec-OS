# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Casi forensi - schede "Primo intervento" e "Linea temporale" (GTK3).

Le costruisce view.open_case, che passa il contesto (caso aperto), la
finestra, la funzione per i lavori lunghi e l'etichetta di stato. Ogni
scheda restituisce (widget, aggiorna): aggiorna() viene richiamata quando si
apre un altro caso o finisce un lavoro.
"""
from __future__ import annotations

import html
import os
import re

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango  # noqa: E402

from nxs_cc.common import icon_button, info_dialog, run_bg
from nxs_case import primo, tempo

try:
    from nxs_i18n import t as _t
except Exception:                # noqa: BLE001
    def _t(key, **kw):
        return key

# toni medi: si leggono sia sui temi scuri sia su quelli chiari
VERDE, ARANCIO, ROSSO = "#22a06b", "#d98a00", "#e0245e"


def _lab(testo, classe="nxs-val", wrap=True):
    l = Gtk.Label(label=testo)
    l.set_xalign(0)
    l.set_line_wrap(wrap)
    l.get_style_context().add_class(classe)
    return l


def _colore(testo, colore):
    return "<span foreground='%s' weight='bold'>%s</span>" % (colore, html.escape(testo))


def _tabella(colonne, tipi, markup=(), espandi=None, larghe=None):
    store = Gtk.ListStore(*tipi)
    tv = Gtk.TreeView(model=store)
    for i, titolo in enumerate(colonne):
        r = Gtk.CellRendererText()
        r.set_property("ellipsize", Pango.EllipsizeMode.END)
        col = Gtk.TreeViewColumn(titolo, r, **({"markup": i} if i in markup else {"text": i}))
        col.set_resizable(True)
        if i == espandi:
            col.set_expand(True)
        if larghe and i in larghe:
            col.set_min_width(larghe[i])
        tv.append_column(col)
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    sc.add(tv)
    return store, tv, sc


def _cartella(win, titolo):
    d = Gtk.FileChooserDialog(title=titolo, transient_for=win, action=Gtk.FileChooserAction.SELECT_FOLDER)
    d.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("cs.pi.choose"), Gtk.ResponseType.OK)
    for base in ("/media", "/mnt", "/run/media"):
        if os.path.isdir(base):
            d.set_current_folder(base)
            break
    r = d.run()
    p = d.get_filename() if r == Gtk.ResponseType.OK else None
    d.destroy()
    return p


# ============================================================================
# PRIMO INTERVENTO
# ============================================================================
def pagina_primo(ctx, win, lavora, stato, serve_caso):
    pg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    pg.set_margin_top(10); pg.set_margin_start(6); pg.set_margin_end(6)
    pg.pack_start(_lab(_t("cs.pi.intro")), False, False, 0)

    riga = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    riga.pack_start(_lab(_t("cs.pi.collection"), "nxs-key", wrap=False), False, False, 0)
    combo = Gtk.ComboBoxText()
    riga.pack_start(combo, True, True, 0)
    b_cerca = icon_button(_t("cs.pi.search"), "view-refresh-symbolic")
    b_scegli = icon_button(_t("cs.pi.folder"), "folder-open-symbolic")
    riga.pack_start(b_cerca, False, False, 0)
    riga.pack_start(b_scegli, False, False, 0)
    pg.pack_start(riga, False, False, 0)

    store, tv, sc = _tabella([_t("cs.pi.col_what"), _t("cs.pi.col_state"), _t("cs.pi.col_items"),
                              _t("cs.pi.col_hash")], (str, str, str, str, str), markup=(1,), espandi=0,
                             larghe={1: 150, 2: 90, 3: 130})
    sc.set_size_request(-1, 228)
    pg.pack_start(sc, False, False, 0)

    pg.pack_start(_lab(_t("cs.pi.look"), "nxs-key", wrap=False), False, False, 0)
    st_s, tv_s, sc_s = _tabella([_t("cs.pi.col_when"), _t("cs.pi.col_what_found"), _t("cs.pi.col_where")],
                                (str, str, str), espandi=1, larghe={0: 150, 2: 220})
    sc_s.set_size_request(-1, 130)
    pg.pack_start(sc_s, True, True, 0)
    sintesi = _lab("")
    sintesi.set_selectable(True)
    pg.pack_start(sintesi, False, False, 0)

    az = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    b_imp = icon_button(_t("cs.pi.import"), "document-import-symbolic", primary=True)
    b_prep = icon_button(_t("cs.pi.prepare"), "drive-removable-media-symbolic")
    b_ind = icon_button(_t("cs.pi.indicators"), "system-search-symbolic")
    b_stix = icon_button(_t("cs.pi.export"), "document-send-symbolic")
    b_inc = icon_button(_t("cs.pi.incident"), "dialog-warning-symbolic")
    for b in (b_imp, b_prep, b_ind, b_stix, b_inc):
        az.pack_start(b, False, False, 0)
    pg.pack_start(az, False, False, 0)

    stato_p = {"voci": {}, "sospetti": [], "extra": []}

    def scelta():
        i = combo.get_active()
        v = stato_p["voci"]
        return v.get(combo.get_active_id()) if i >= 0 else None

    def riempi_combo(seleziona=None):
        c = ctx["caso"]
        combo.remove_all()
        stato_p["voci"] = {}
        imp = primo.importate(c) if c else []
        nomi = {i["nome"] for i in imp}
        for i in imp:
            stato_p["voci"][i["cartella"]] = i
            combo.append(i["cartella"], "%s · %s · %s · %s" % (i["computer"], i["tipo"], i["inizio"], _t("cs.pi.imported")))
        for i in primo.trova(stato_p["extra"]):
            if i["nome"] not in nomi:
                stato_p["voci"][i["cartella"]] = i
                combo.append(i["cartella"], "%s · %s · %s · %s" % (i["computer"], i["tipo"], i["inizio"], _t("cs.pi.to_import")))
        if not stato_p["voci"]:
            combo.append("", _t("cs.pi.none"))
        combo.set_active_id(seleziona) if seleziona in stato_p["voci"] else combo.set_active(0)
        mostra()

    NOMI = {"processi": "cs.pi.v.processes", "connessioni": "cs.pi.v.connections", "utenti": "cs.pi.v.users",
            "avvio": "cs.pi.v.autorun", "eventi": "cs.pi.v.events", "browser": "cs.pi.v.browser",
            "indicatori": "cs.pi.v.indicators"}

    def mostra(*_a):
        store.clear()
        st_s.clear()
        info = scelta()
        es = info.get("esito") if info else None
        stato_p["sospetti"] = es.get("sospetti", []) if es else []
        for vid in primo.VOCI:
            v = next((x for x in (es or {}).get("voci", []) if x["id"] == vid), None)
            if not info:
                s, n, h = "", "", ""
            elif not es:
                s, n, h = html.escape(_t("cs.pi.to_import")), "—", "—"
            elif v["stato"] == "assente":
                s, n, h = html.escape(_t("cs.pi.not_collected")), "—", "—"
            elif v.get("sospetti"):
                s = _colore(_t("cs.pi.n_look", n=v["sospetti"]), ARANCIO)
                n, h = str(v["n"]), (v["sha256"][:4] + "…" + v["sha256"][-4:]) if v["sha256"] else "—"
            else:
                s = _colore(_t("cs.pi.done"), VERDE)
                n, h = str(v["n"]), (v["sha256"][:4] + "…" + v["sha256"][-4:]) if v["sha256"] else "—"
            store.append([_t(NOMI[vid]), s, n, h, vid])
        filtra_sospetti(None)
        if not info:
            sintesi.set_markup(html.escape(_t("cs.pi.how")))
        elif not es:
            sintesi.set_markup(html.escape(_t("cs.pi.ready", nome=info["nome"])))
        else:
            ver = es.get("verifica", {})
            testo = []
            if stato_p["sospetti"]:
                testo.append(_colore(_t("cs.pi.summary", n=len(stato_p["sospetti"])), ARANCIO) + " " +
                             html.escape(" · ".join(s["testo"] for s in stato_p["sospetti"][:3])))
            else:
                testo.append(_colore(_t("cs.pi.nothing"), VERDE))
            if ver.get("diversi") or ver.get("mancanti"):
                testo.append(_colore(_t("cs.pi.mismatch", n=len(ver["diversi"]) + len(ver["mancanti"])), ROSSO))
            else:
                testo.append(html.escape(_t("cs.pi.verified", n=ver.get("ok", 0))))
            sintesi.set_markup("\n".join(testo))
        importata = bool(es)
        b_imp.set_sensitive(bool(info) and not importata)
        for b in (b_stix, b_inc):
            b.set_sensitive(importata)

    def filtra_sospetti(_sel):
        st_s.clear()
        m, it = tv.get_selection().get_selected()
        cat = m[it][4] if it else None
        for s in stato_p["sospetti"]:
            if cat and not (s["cat"] == cat or (cat == "indicatori" and s.get("indicatore"))):
                continue
            st_s.append([s.get("quando") or "—", s["testo"], s.get("dove") or ""])

    def on_cerca(_w):
        riempi_combo(combo.get_active_id())
        n = sum(1 for i in stato_p["voci"].values() if not i.get("esito"))
        stato.set_text(_t("cs.pi.found", n=n))

    def on_scegli(_w):
        p = _cartella(win, _t("cs.pi.folder"))
        if not p:
            return
        trovate = primo.trova([p])
        if not trovate:
            info_dialog(_t("cs.pi.none_here"), _t("cs.pi.none_here_body"), "warning", win)
            return
        stato_p["extra"].append(p)
        riempi_combo(trovate[0]["cartella"])

    def on_importa(_w):
        if not serve_caso():
            return
        info = scelta()
        if not info:
            return
        c = ctx["caso"]
        ctx["sel_primo"] = os.path.join(c.dir, "primo-intervento", info["nome"])
        lavora(lambda a: primo.importa(c, info["cartella"], a), _t("cs.pi.import"))

    def on_prepara(_w):
        p = _cartella(win, _t("cs.pi.prepare_where"))
        if not p:
            return
        try:
            d = primo.prepara(p)
        except PermissionError:
            info_dialog(_t("cs.pi.readonly"), _t("cs.pi.readonly_body"), "warning", win)
            return
        except (OSError, ValueError) as e:
            info_dialog(_t("cs.pi.prepare"), str(e), "error", win)
            return
        info_dialog(_t("cs.pi.prepared"), _t("cs.pi.prepared_body", dove=d), "info", win)

    def on_indicatori(_w):
        if not serve_caso():
            return
        c = ctx["caso"]
        d = Gtk.Dialog(title=_t("cs.pi.indicators"), transient_for=win, modal=True)
        d.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("cs.pi.ind_add"), Gtk.ResponseType.OK)
        d.set_default_size(620, 420)
        box = d.get_content_area()
        box.set_spacing(8)
        for m in ("set_margin_top", "set_margin_bottom", "set_margin_start", "set_margin_end"):
            getattr(box, m)(12)
        gia = primo.indicatori(c)
        box.pack_start(_lab(_t("cs.pi.ind_intro", n=len(gia))), False, False, 0)
        tvt = Gtk.TextView()
        tvt.set_wrap_mode(Gtk.WrapMode.CHAR)
        s = Gtk.ScrolledWindow()
        s.add(tvt)
        box.pack_start(s, True, True, 0)
        caricati = {"voci": [], "fonte": "elenco incollato"}
        lab_file = _lab("")
        b_file = icon_button(_t("cs.pi.ind_file"), "document-open-symbolic")

        def on_file(_b):
            f = Gtk.FileChooserDialog(title=_t("cs.pi.ind_file"), transient_for=d, action=Gtk.FileChooserAction.OPEN)
            f.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("cs.pi.choose"), Gtk.ResponseType.OK)
            if f.run() == Gtk.ResponseType.OK:
                p = f.get_filename()
                try:
                    with open(p, encoding="utf-8", errors="replace") as fh:
                        caricati["voci"] = primo.leggi_indicatori(os.path.basename(p), fh.read())
                    caricati["fonte"] = os.path.basename(p)
                    lab_file.set_text(_t("cs.pi.ind_read", n=len(caricati["voci"]), file=os.path.basename(p)))
                except (OSError, ValueError) as e:
                    lab_file.set_text(str(e))
            f.destroy()
        b_file.connect("clicked", on_file)
        rf = Gtk.Box(spacing=6)
        rf.pack_start(b_file, False, False, 0)
        rf.pack_start(lab_file, True, True, 0)
        box.pack_start(rf, False, False, 0)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            b = tvt.get_buffer()
            testo = b.get_text(b.get_start_iter(), b.get_end_iter(), True)
            n = 0
            if testo.strip():
                n += primo.aggiungi_indicatori(c, primo.leggi_indicatori("elenco", testo), "elenco incollato")
            if caricati["voci"]:
                n += primo.aggiungi_indicatori(c, caricati["voci"], caricati["fonte"])
            d.destroy()
            if n:
                # le raccolte gia' importate si riesaminano con i nuovi indicatori
                def riesamina(a):
                    for i in primo.importate(c):
                        primo.esamina(c, i["nome"], a)
                    return (True, _t("cs.pi.ind_done", n=n))
                lavora(riesamina, _t("cs.pi.indicators"))
            else:
                stato.set_text(_t("cs.pi.ind_none"))
        else:
            d.destroy()

    def on_stix(_w):
        info = scelta()
        if not (info and info.get("esito")):
            return
        dest, n = primo.esporta_stix(ctx["caso"], info["nome"])
        stato.set_text(_t("cs.pi.exported", n=n, file=dest))

    def on_incidente(_w):
        info = scelta()
        if not (info and info.get("esito")):
            return
        try:
            ente, inc = primo.apri_incidente(ctx["caso"], info["nome"])
        except ImportError:
            info_dialog(_t("cs.pi.incident"), _t("cs.pi.no_presidio"), "warning", win)
            return
        except LookupError:
            info_dialog(_t("cs.pi.incident"), _t("cs.pi.no_ente"), "warning", win)
            run_bg(["nxs-presidio"])
            return
        stato.set_text(_t("cs.pi.inc_done", id=inc["id"], ente=ente.get("nome", "")))
        run_bg(["nxs-presidio"])

    combo.connect("changed", mostra)
    tv.get_selection().connect("changed", filtra_sospetti)
    b_cerca.connect("clicked", on_cerca)
    b_scegli.connect("clicked", on_scegli)
    b_imp.connect("clicked", on_importa)
    b_prep.connect("clicked", on_prepara)
    b_ind.connect("clicked", on_indicatori)
    b_stix.connect("clicked", on_stix)
    b_inc.connect("clicked", on_incidente)
    return pg, lambda: riempi_combo(ctx.pop("sel_primo", None) or combo.get_active_id())


# ============================================================================
# LINEA TEMPORALE
# ============================================================================
_DATA = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:[ ,T]+(\d{1,2})[:.](\d{2}))?|(\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d))?")


def periodo(testo):
    """'11/12/2026 22:00 -> 12/12/2026 02:00' -> ('2026-12-11 22:00:00', '2026-12-12 02:00:59')."""
    out = []
    for m in _DATA.finditer(testo or ""):
        if m.group(1):
            g, me, a, h, mi = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        else:
            a, me, g, h, mi = m.group(6), m.group(7), m.group(8), m.group(9), m.group(10)
        out.append(("%s-%02d-%02d" % (a, int(me), int(g)), h, mi))
    da = a = ""
    if out:
        d, h, mi = out[0]
        da = "%s %02d:%s:00" % (d, int(h), mi) if h else d + " 00:00:00"
    if len(out) > 1:
        d, h, mi = out[1]
        a = "%s %02d:%s:59" % (d, int(h), mi) if h else d + " 23:59:59"
    return da, a


def pagina_tempo(ctx, win, lavora, stato, serve_caso):
    pg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    pg.set_margin_top(10); pg.set_margin_start(6); pg.set_margin_end(6)
    pg.pack_start(_lab(_t("cs.tl.intro")), False, False, 0)

    riga = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    e_per = Gtk.Entry()
    e_per.set_placeholder_text(_t("cs.tl.period_ph"))
    e_par = Gtk.Entry()
    e_par.set_placeholder_text(_t("cs.tl.word_ph"))
    e_par.set_width_chars(16)
    c_tipo = Gtk.ComboBoxText()
    c_tipo.append("", _t("cs.tl.all_types"))
    for t in tempo.TIPI:
        c_tipo.append(t, _t("cs.tl.type." + t.lower()))
    c_tipo.set_active(0)
    c_seg = Gtk.ComboBoxText()
    c_seg.append("", _t("cs.tl.all_events"))
    c_seg.append("1", _t("cs.tl.marked_only"))
    c_seg.set_active(0)
    b_filtra = icon_button(_t("cs.tl.filter"), "edit-find-symbolic")
    riga.pack_start(e_per, True, True, 0)
    riga.pack_start(e_par, False, False, 0)
    for w in (c_tipo, c_seg, b_filtra):
        riga.pack_start(w, False, False, 0)
    pg.pack_start(riga, False, False, 0)

    store, tv, sc = _tabella([_t("cs.tl.col_when"), _t("cs.tl.col_type"), _t("cs.tl.col_event"),
                              _t("cs.tl.col_source"), "★"], (str, str, str, str, str, int, str),
                             markup=(4,), espandi=2, larghe={0: 150, 1: 80, 3: 210})
    pg.pack_start(sc, True, True, 0)
    dett = _lab("")
    dett.set_selectable(True)
    dett.set_ellipsize(Pango.EllipsizeMode.END)
    dett.set_line_wrap(False)
    pg.pack_start(dett, False, False, 0)

    az = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    b_cos = icon_button(_t("cs.tl.build"), "view-sort-ascending-symbolic", primary=True)
    b_csv = icon_button(_t("cs.tl.csv"), "document-save-symbolic")
    conta = _lab("", "nxs-key", wrap=False)
    az.pack_start(b_cos, False, False, 0)
    az.pack_start(b_csv, False, False, 0)
    az.pack_start(conta, False, False, 0)
    pg.pack_start(az, False, False, 0)
    righe_vista = {"r": [], "n": (0, 0, 0)}
    TIPO_T = {t: _t("cs.tl.type." + t.lower()) for t in tempo.TIPI}

    def stella(s):
        return _colore("★", ARANCIO) if s else "<span alpha='40%'>☆</span>"

    def aggiorna(*_a):
        store.clear()
        dett.set_text("")
        c = ctx["caso"]
        st = tempo.stato(c) if c else None
        b_csv.set_sensitive(bool(st and st["totale"]))
        if not st:
            righe_vista["r"] = []
            conta.set_text(_t("cs.tl.empty") if c else "")
            return
        da, a = periodo(e_per.get_text())
        righe, tot = tempo.filtra(c, da, a, c_tipo.get_active_id() or "", c_seg.get_active_id() == "1",
                                  e_par.get_text().strip())
        righe_vista["r"] = righe
        for r in righe:
            store.append([r[1], TIPO_T.get(r[2], r[2]), r[3], r[4], stella(r[6]), r[0], r[5]])
        righe_vista["n"] = (st["totale"], tot, len(righe))
        conta.set_text(_t("cs.tl.count", tot=st["totale"], filt=tot, shown=len(righe), marked=st["segnati"]))

    def on_sel(sel):
        m, it = sel.get_selected()
        dett.set_text(("%s · %s" % (m[it][2], m[it][6])).strip(" ·") if it else "")
        dett.set_tooltip_text(m[it][6] if it else None)

    def alterna(path):
        it = store.get_iter(path)
        eid = store[it][5]
        nuovo = "★" not in store[it][4]
        tempo.segna(ctx["caso"], eid, nuovo)
        store[it][4] = stella(nuovo)
        st = tempo.stato(ctx["caso"])
        if st:
            t, f, n = righe_vista["n"]
            conta.set_text(_t("cs.tl.count", tot=t, filt=f, shown=n, marked=st["segnati"]))

    def on_clic(w, ev):
        if ev.button != 1:
            return False
        r = w.get_path_at_pos(int(ev.x), int(ev.y))
        if r and r[1] == w.get_column(4):
            alterna(r[0])
            return True
        return False

    def on_costruisci(_w):
        if not serve_caso():
            return
        c = ctx["caso"]
        lavora(lambda a: tempo.costruisci(c, a), _t("cs.tl.build"))

    def on_csv(_w):
        if not righe_vista["r"]:
            return
        p = tempo.esporta_csv(ctx["caso"], righe_vista["r"])
        stato.set_text(_t("cs.tl.exported", n=len(righe_vista["r"]), file=p))

    tv.get_selection().connect("changed", on_sel)
    tv.connect("button-press-event", on_clic)
    tv.connect("row-activated", lambda w, p, c: alterna(p))
    b_filtra.connect("clicked", aggiorna)
    e_per.connect("activate", aggiorna)
    e_par.connect("activate", aggiorna)
    c_tipo.connect("changed", aggiorna)
    c_seg.connect("changed", aggiorna)
    b_cos.connect("clicked", on_costruisci)
    b_csv.connect("clicked", on_csv)
    return pg, aggiorna
