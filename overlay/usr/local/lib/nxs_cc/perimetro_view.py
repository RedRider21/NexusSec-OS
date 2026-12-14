# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Centro di Controllo -> "Perimetro autorizzato".

Due scelte indipendenti (strumenti / IA): nessun limite oppure solo dentro il
perimetro dell'incarico. La logica sta in nxs_profiles.perimetro (la stessa
usata da nxs-tool, dalla guardia del terminale e dall'IA): qui solo GTK3.
"""
from __future__ import annotations

import json
import subprocess

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from nxs_cc.common import panel_window, icon_button, info_dialog  # noqa: E402
from nxs_profiles import perimetro as P  # noqa: E402

try:
    from nxs_i18n import t as _t
except Exception:                          # noqa: BLE001
    def _t(key, **kw):
        return key

VERDE, ROSSO, GRIGIO = "#22a06b", "#e0245e", "#7f95a3"


def _lab(testo="", classe="nxs-val", wrap=True):
    l = Gtk.Label(label=testo)
    l.set_xalign(0)
    l.set_line_wrap(wrap)
    l.get_style_context().add_class(classe)
    return l


def _esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _data_vista(iso):
    d = P._data(iso or "")
    return d.strftime("%d/%m/%Y") if d else (iso or "")


def _data_iso(testo):
    d = P._data(testo or "")
    return d.isoformat() if d else (testo or "").strip()


def _scelta(titolo, spiegazione):
    """Riquadro con due pulsanti radio: nessun limite / solo nel perimetro."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.pack_start(_lab(titolo, "nxs-key", False), False, False, 0)
    r0 = Gtk.RadioButton.new_with_label(None, _t("pe.none"))
    r1 = Gtk.RadioButton.new_with_label_from_widget(r0, _t("pe.only"))
    riga = Gtk.Box(spacing=16)
    riga.pack_start(r0, False, False, 0)
    riga.pack_start(r1, False, False, 0)
    box.pack_start(riga, False, False, 0)
    box.pack_start(_lab(spiegazione), False, False, 0)
    return box, r1


def _testo(righe_iniziali, altezza=90):
    tv = Gtk.TextView()
    tv.set_wrap_mode(Gtk.WrapMode.NONE)
    tv.get_buffer().set_text("\n".join(righe_iniziali))
    sw = Gtk.ScrolledWindow()
    sw.set_min_content_height(altezza)
    sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    sw.add(tv)
    return sw, tv


def _righe(tv):
    b = tv.get_buffer()
    testo = b.get_text(b.get_start_iter(), b.get_end_iter(), False)
    return [x.strip() for x in testo.replace(",", "\n").splitlines() if x.strip()]


def open_perimetro(_btn=None):
    win, body = panel_window(_t("pe.title"), 820, 760)
    try:                                   # pratica a cui si riferisce (nxs_pratiche)
        from nxs_pratiche import corrente as _pc
        _e = _pc.etichetta()
        _pl = Gtk.Label(label=_t("pt.in_use", e=_e) if _e else _t("pt.free"))
        _pl.set_xalign(0); _pl.get_style_context().add_class("nxs-card-title")
        body.pack_start(_pl, False, False, 0)
    except Exception:                      # noqa: BLE001
        pass
    d = P.carica()

    body.pack_start(_lab(_t("pe.intro")), False, False, 0)

    scelte = Gtk.Box(spacing=24, homogeneous=True)
    b_str, r_str = _scelta(_t("pe.tools"), _t("pe.tools_sub"))
    # i comandi dell'IA seguono la modalita' scelta nell'Assistente IA
    # (spenta / con perimetro / libera): qui solo il promemoria
    b_ia = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    b_ia.pack_start(_lab(_t("pe.ai"), "nxs-key", False), False, False, 0)
    try:
        from nxs_ai import config as _aic
        _modo = _aic.modo_esecuzione()
    except Exception:                      # noqa: BLE001
        _modo = "spenta"
    b_ia.pack_start(_lab(_t("ia.pe_mode", m=_t("ia.mode." + _modo))), False, False, 0)
    _bm = Gtk.Button(label=_t("ia.pe_change"))
    _bm.set_halign(Gtk.Align.START)
    _bm.connect("clicked", lambda _b: subprocess.Popen(["nxs-ai", "finestra"],
                                                        start_new_session=True))
    b_ia.pack_start(_bm, False, False, 0)
    r_str.set_active(d["limite"] == "perimetro")
    scelte.pack_start(b_str, True, True, 0)
    scelte.pack_start(b_ia, True, True, 0)
    body.pack_start(scelte, False, False, 0)

    # ---- dati dell'incarico ----------------------------------------------
    body.pack_start(_lab(_t("pe.job"), "nxs-key", False), False, False, 4)
    g = Gtk.Grid(column_spacing=10, row_spacing=6)
    campi = {}
    voci = (("incarico", "pe.f.job", d["incarico"]), ("committente", "pe.f.client", d["committente"]),
            ("autorizzato_da", "pe.f.auth", d["autorizzato_da"]), ("riferimento", "pe.f.ref", d["riferimento"]),
            ("dal", "pe.f.from", _data_vista(d["dal"])), ("al", "pe.f.to", _data_vista(d["al"])),
            ("orario", "pe.f.hours", d["orario"]))
    for i, (k, chiave, val) in enumerate(voci):
        e = Gtk.Entry()
        e.set_text(val or "")
        e.set_hexpand(True)
        if k in ("dal", "al"):
            e.set_placeholder_text("gg/mm/aaaa")
        if k == "orario":
            e.set_placeholder_text("09:00-18:00")
        campi[k] = e
        g.attach(_lab(_t(chiave), "nxs-val", False), (i % 2) * 2, i // 2, 1, 1)
        g.attach(e, (i % 2) * 2 + 1, i // 2, 1, 1)
    body.pack_start(g, False, False, 0)

    # ---- bersagli ---------------------------------------------------------
    body.pack_start(_lab(_t("pe.targets"), "nxs-key", False), False, False, 4)
    body.pack_start(_lab(_t("pe.targets_sub")), False, False, 0)
    colonne = Gtk.Box(spacing=10, homogeneous=True)
    aree = {}
    for k, chiave in (("reti", "pe.f.nets"), ("domini", "pe.f.domains"), ("esclusi", "pe.f.excl")):
        c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        c.pack_start(_lab(_t(chiave), "nxs-val", False), False, False, 0)
        sw, tv = _testo(d[k])
        aree[k] = tv
        c.pack_start(sw, True, True, 0)
        colonne.pack_start(c, True, True, 0)
    body.pack_start(colonne, False, False, 0)

    # ---- prova ------------------------------------------------------------
    riga_p = Gtk.Box(spacing=8)
    e_prova = Gtk.Entry()
    e_prova.set_placeholder_text(_t("pe.test_ph"))
    e_prova.set_hexpand(True)
    b_prova = icon_button(_t("pe.test"), "system-search-symbolic")
    riga_p.pack_start(e_prova, True, True, 0)
    riga_p.pack_start(b_prova, False, False, 0)
    body.pack_start(riga_p, False, False, 4)
    esito = _lab("")
    esito.set_use_markup(True)
    body.pack_start(esito, False, False, 0)

    # ---- pulsanti ---------------------------------------------------------
    barra = Gtk.Box(spacing=8)
    b_imp = icon_button(_t("pe.import"), "document-open-symbolic")
    b_esp = icon_button(_t("pe.export"), "document-save-as-symbolic")
    b_salva = icon_button(_t("pe.save"), "document-save-symbolic", primary=True)
    barra.pack_start(b_imp, False, False, 0)
    barra.pack_start(b_esp, False, False, 0)
    barra.pack_end(b_salva, False, False, 0)
    body.pack_start(barra, False, False, 6)
    stato = _lab("")
    stato.set_use_markup(True)
    body.pack_start(stato, False, False, 0)

    def leggi():
        nuovo = dict(P.VUOTO)
        nuovo["limite"] = "perimetro" if r_str.get_active() else "nessuno"
        nuovo["limite_ia"] = d.get("limite_ia", "nessuno")    # non piu' usato: vedi Assistente IA
        for k, e in campi.items():
            v = e.get_text().strip()
            nuovo[k] = _data_iso(v) if k in ("dal", "al") else v
        for k, tv in aree.items():
            nuovo[k] = _righe(tv)
        return nuovo

    def mostra_stato(dd):
        testo = _t("pe.saved", hash=P.impronta(dd)[:16])
        t = P.fuori_tempo(dd)
        if t and "perimetro" in (dd["limite"], dd["limite_ia"]):
            testo += "\n<span foreground='%s'>%s</span>" % (ROSSO, _esc(_t("pe.now_out") + " " + t))
        stato.set_markup(testo)

    def salva(_b=None):
        try:
            dd = P.salva(leggi())
        except ValueError as ex:
            stato.set_markup("<span foreground='%s'>%s</span>" % (ROSSO, _esc(str(ex))))
            return
        mostra_stato(dd)

    def prova(_b=None):
        q = e_prova.get_text().strip()
        if not q:
            return
        e = P.verifica(q, dati=dict(leggi(), limite="perimetro"))
        if not e["bersagli"]:
            esito.set_markup("<span foreground='%s'>%s</span>" % (GRIGIO, _esc(_t("pe.no_target"))))
            return
        righe = []
        for testo, ok, motivo in e["bersagli"]:
            righe.append("<span foreground='%s'><b>%s</b></span>  %s%s" % (
                VERDE if ok else ROSSO, _esc(_t("pe.ok") if ok else _t("pe.out")), _esc(testo),
                ("  (" + _esc(motivo) + ")") if motivo else ""))
        esito.set_markup("\n".join(righe))

    def importa(_b):
        dlg = Gtk.FileChooserDialog(title=_t("pe.import"), parent=win, action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("pe.import"), Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.add_pattern("*.json")
        dlg.set_filter(f)
        if dlg.run() == Gtk.ResponseType.OK:
            try:
                dati = json.load(open(dlg.get_filename(), encoding="utf-8"))
                for k, e in campi.items():
                    v = str(dati.get(k, "") or "")
                    e.set_text(_data_vista(v) if k in ("dal", "al") else v)
                for k, tv in aree.items():
                    v = dati.get(k, [])
                    tv.get_buffer().set_text("\n".join(v if isinstance(v, list) else str(v).split()))
                stato.set_markup(_esc(_t("pe.imported")))
            except (OSError, ValueError) as ex:
                info_dialog(_t("pe.import"), str(ex), level="warn")
        dlg.destroy()

    def esporta(_b):
        dlg = Gtk.FileChooserDialog(title=_t("pe.export"), parent=win, action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons(_t("v.cancel"), Gtk.ResponseType.CANCEL, _t("pe.export"), Gtk.ResponseType.OK)
        dlg.set_do_overwrite_confirmation(True)
        dlg.set_current_name("perimetro.json")
        if dlg.run() == Gtk.ResponseType.OK:
            try:
                with open(dlg.get_filename(), "w", encoding="utf-8") as f:
                    json.dump(leggi(), f, indent=2, ensure_ascii=False)
            except OSError as ex:
                info_dialog(_t("pe.export"), str(ex), level="warn")
        dlg.destroy()

    b_salva.connect("clicked", salva)
    b_prova.connect("clicked", prova)
    e_prova.connect("activate", prova)
    b_imp.connect("clicked", importa)
    b_esp.connect("clicked", esporta)

    try:
        from nxs_cc import guida
        guida.pulsante(win, "perimetro", lambda: "inizio")
    except Exception:                                   # noqa: BLE001
        pass
    mostra_stato(d)
    win.show_all()
    return win
