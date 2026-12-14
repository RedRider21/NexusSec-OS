# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Assistente IA - conversazione con esecuzione CONFERMATA (fase 2).

L'IA propone, l'operatore decide: ogni comando proposto compare in una riga
con un semaforo (verde si puo' eseguire, arancio usa la rete, rosso bloccato
con il motivo) e i pulsanti Esegui / Modifica / Scarta. Nulla parte senza il
clic. Con una pratica aperta l'IA ne conosce tipologia, perimetro e reperti;
l'uscita e i file prodotti finiscono nella pratica (registro, relazione,
mappa). Logica in nxs_ai.executor (valuta / Esecuzione), qui solo GTK3.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from nxs_cc.common import icon_button, panel_window  # noqa: E402
from nxs_ai import agent, backend, config, executor  # noqa: E402

try:
    from nxs_i18n import t as _t
except Exception:                          # noqa: BLE001
    def _t(key, **kw):
        return key

COLORE = {"ok": "#4cd08a", "rete": "#ffaa00", "bloccato": "#ff5a8a", "fatto": "#4fb6c6",
          "corso": "#4fb6c6"}
_BLOCCO = re.compile(r"```[a-zA-Z0-9]*\n(.*?)```", re.S)


def _lab(testo="", classe="nxs-val", wrap=True, sel=False):
    lab = Gtk.Label(label=testo)
    lab.set_xalign(0)
    lab.set_line_wrap(wrap)
    if wrap:
        lab.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    lab.set_selectable(sel)
    if classe:
        lab.get_style_context().add_class(classe)
    return lab


def _mono(testo):
    """Etichetta a larghezza fissa (comandi), selezionabile."""
    lab = _lab("", "nxs-val", sel=True)
    _set_mono(lab, testo)
    return lab


def _set_mono(lab, testo):
    lab.set_markup("<tt>%s</tt>" % GLib.markup_escape_text(testo))


def _mostra(*widgets):
    """show() per widget con no_show_all: show_all() li ignorerebbe (anche il
    contenuto), quindi si mostra prima l'interno e poi il widget."""
    for w in widgets:
        if isinstance(w, Gtk.Container):
            for c in w.get_children():
                c.show_all()
        w.show()


def _testo_pulsante(btn, testo):
    """Cambia il testo di un icon_button (icona + etichetta in un Box)."""
    for w in btn.get_child().get_children():
        if isinstance(w, Gtk.Label):
            w.set_text(testo)


def _punto(colore):
    lab = Gtk.Label()
    lab.set_markup('<span foreground="%s" size="large">●</span>' % colore)
    lab.set_valign(Gtk.Align.START)
    return lab


def _pulito(testo):
    """Testo della risposta senza i blocchi di codice e senza il grassetto markdown."""
    testo = re.sub(r"\*\*(.+?)\*\*", r"\1", testo)
    testo = re.sub(r"^#{1,4}\s*", "", testo, flags=re.M)
    return testo.strip()


def _modo_testo(m):
    return _t("ia.mode." + m)


def _etichetta_pratica():
    try:
        from nxs_pratiche import corrente
        e = corrente.etichetta()
        return (_t("pt.in_use", e=e), True) if e else (_t("ia.free"), False)
    except Exception:                      # noqa: BLE001
        return (_t("ia.free"), False)


class RigaComando(Gtk.Box):
    """Un comando proposto: semaforo, testo, pulsanti, avanzamento e uscita."""

    def __init__(self, finestra, cmd):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.finestra, self.cmd = finestra, cmd
        self.esito, self.esec, self.stato = {}, None, "nuovo"
        self.get_style_context().add_class("nxs-card")
        self.set_margin_top(2); self.set_margin_bottom(2)

        self.riga = Gtk.Box(spacing=8)
        self.pallino = _punto(COLORE["ok"])
        self.riga.pack_start(self.pallino, False, False, 0)
        self.testo = _mono(cmd)
        self.riga.pack_start(self.testo, True, True, 0)
        self.voce = Gtk.Entry()
        self.voce.set_no_show_all(True)
        self.voce.connect("activate", lambda _e: self._fine_modifica())
        self.riga.pack_start(self.voce, True, True, 0)
        self.b_esegui = icon_button(_t("ia.run"), "media-playback-start-symbolic", primary=True)
        self.b_installa = icon_button("", "folder-download-symbolic")
        self.b_modifica = icon_button(_t("ia.edit"), "document-edit-symbolic")
        self.b_scarta = icon_button(_t("ia.discard"), "edit-delete-symbolic")
        self.b_ferma = icon_button(_t("ia.stop"), "process-stop-symbolic")
        for b in (self.b_esegui, self.b_installa, self.b_modifica, self.b_scarta, self.b_ferma):
            b.set_no_show_all(True)
            b.set_valign(Gtk.Align.START)
            self.riga.pack_start(b, False, False, 0)
        self.pack_start(self.riga, False, False, 0)

        self.motivo = _lab("", "nxs-footer")
        self.motivo.set_margin_start(26)
        self.pack_start(self.motivo, False, False, 0)

        self.avanz = Gtk.Box(spacing=8)
        self.avanz.set_margin_start(26)
        self.barra = Gtk.ProgressBar()
        self.barra.set_size_request(220, -1)
        self.tempo = _lab("", "nxs-footer", wrap=False)
        self.avanz.pack_start(self.barra, False, False, 0)
        self.avanz.pack_start(self.tempo, False, False, 0)
        self.avanz.set_no_show_all(True)
        self.pack_start(self.avanz, False, False, 0)

        self.uscita_buf = Gtk.TextBuffer()
        tv = Gtk.TextView(buffer=self.uscita_buf)
        tv.set_editable(False); tv.set_cursor_visible(False)
        tv.set_monospace(True); tv.set_wrap_mode(Gtk.WrapMode.CHAR)
        self.uscita_sc = Gtk.ScrolledWindow()
        self.uscita_sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.uscita_sc.set_size_request(-1, 150)
        self.uscita_sc.set_margin_start(26)
        self.uscita_sc.add(tv)
        self.uscita_sc.set_no_show_all(True)
        tv.show()
        self.pack_start(self.uscita_sc, False, False, 0)

        self.reg = _lab("", "nxs-footer")
        self.reg.set_margin_start(26)
        self.reg.set_no_show_all(True)
        self.pack_start(self.reg, False, False, 0)

        self.b_esegui.connect("clicked", lambda _b: self.esegui())
        self.b_installa.connect("clicked", lambda _b: self.installa())
        self.b_modifica.connect("clicked", lambda _b: self._modifica())
        self.b_scarta.connect("clicked", lambda _b: self.destroy())
        self.b_ferma.connect("clicked", lambda _b: self.ferma())
        self.valuta()

    # ---- semaforo
    def valuta(self):
        if self.stato not in ("nuovo",):
            return
        # nel registro un comando fuori perimetro si annota una volta per riga/testo
        prima = getattr(self, "_valutato", None) != self.cmd
        self._valutato = self.cmd
        self.esito = executor.valuta(self.cmd, registra=prima)
        e = self.esito
        for b in (self.b_esegui, self.b_installa, self.b_modifica, self.b_scarta, self.b_ferma):
            b.hide()
        _mostra(self.b_modifica); _mostra(self.b_scarta)
        note = []
        if e["livello"] != "ok":
            colore = COLORE["bloccato"]
            testo = executor.motivo_testo(e, _t)
            self.motivo.get_style_context().add_class("nxs-alert")
        else:
            self.motivo.get_style_context().remove_class("nxs-alert")
            colore = COLORE["rete"] if e["rete"] else COLORE["ok"]
            note.append(_t("ia.net") if e["rete"] else _t("ia.local"))
            if "nel-perimetro" in e["note"]:
                note.append(_t("ia.in_scope"))
            elif e["modo"] == "libera" and e["rete"]:
                note.append(_t("ia.free_mode"))
            if e["strumento"] and e["installato"] is False:
                _testo_pulsante(self.b_installa, _t("ia.install", t=e["strumento"]))
                _mostra(self.b_installa)
                note.append(_t("ia.not_installed", t=e["strumento"]))
            else:
                _mostra(self.b_esegui)
                if e["strumento"]:
                    note.append(_t("ia.installed", t=e["strumento"]))
            testo = " · ".join(note)
        self.pallino.set_markup('<span foreground="%s" size="large">●</span>' % colore)
        self.motivo.set_text(testo)

    def _modifica(self):
        self.voce.set_text(self.cmd)
        self.testo.hide(); self.voce.show(); self.voce.grab_focus()

    def _fine_modifica(self):
        nuovo = self.voce.get_text().strip()
        if nuovo:
            self.cmd = nuovo
            _set_mono(self.testo, nuovo)
        self.voce.hide(); self.testo.show()
        self.valuta()

    # ---- installazione (stesso percorso del menu, su clic)
    def installa(self):
        st = self.esito.get("strumento")
        if not st:
            return
        self.stato = "installo"
        for b in (self.b_installa, self.b_modifica, self.b_scarta):
            b.hide()
        _mostra(self.avanz); self.uscita_sc.show()
        self.tempo.set_text(_t("ia.installing", t=st))
        GLib.timeout_add(150, self._pulsa)

        def lavora():
            ok = False
            try:
                from nxs_profiles import isolation
                ok = isolation.install(st, log=lambda r: GLib.idle_add(self._aggiungi, str(r) + "\n"))
            except Exception as ex:        # noqa: BLE001
                GLib.idle_add(self._aggiungi, "%s\n" % ex)
            GLib.idle_add(self._installato, ok)
        threading.Thread(target=lavora, daemon=True).start()

    def _installato(self, ok):
        self.stato = "nuovo"
        self.avanz.hide()
        if not ok:
            self.motivo.set_text(_t("ia.install_failed"))
            _mostra(self.b_modifica); _mostra(self.b_scarta); _mostra(self.b_installa)
            return False
        self.uscita_sc.hide()
        self.valuta()
        return False

    # ---- esecuzione
    def esegui(self):
        e = executor.valuta(self.cmd, registra=False)   # rivalutato al momento del clic
        self.esito = e
        if e["livello"] != "ok" or (e["strumento"] and e["installato"] is False):
            self.valuta()
            return
        self.stato = "corso"
        for b in (self.b_esegui, self.b_modifica, self.b_scarta):
            b.hide()
        _mostra(self.b_ferma)
        _mostra(self.avanz); self.uscita_sc.show()
        self.uscita_buf.set_text("")
        self.pallino.set_markup('<span foreground="%s" size="large">●</span>' % COLORE["corso"])
        self.t0 = time.time()
        GLib.timeout_add(150, self._pulsa)
        self.esec = executor.Esecuzione(
            self.cmd, e, su_riga=lambda r: GLib.idle_add(self._aggiungi, r),
            su_fine=lambda *a: GLib.idle_add(self._finito, *a))
        self.esec.avvia()
        self.finestra.in_corso(+1)

    def ferma(self):
        if self.esec:
            self.esec.ferma()
            self.b_ferma.set_sensitive(False)

    def _pulsa(self):
        if self.stato not in ("corso", "installo"):
            return False
        self.barra.pulse()
        if self.stato == "corso":
            s = int(time.time() - self.t0)
            self.tempo.set_text(_t("ia.running", t="%d min %02d s" % (s // 60, s % 60)))
        return True

    def _aggiungi(self, riga):
        fine = self.uscita_buf.get_end_iter()
        self.uscita_buf.insert(fine, riga)
        n = self.uscita_buf.get_line_count()
        if n > 400:                              # tieni le ultime righe
            a = self.uscita_buf.get_start_iter()
            b = self.uscita_buf.get_iter_at_line(n - 400)
            self.uscita_buf.delete(a, b)
        adj = self.uscita_sc.get_vadjustment()
        GLib.idle_add(lambda: adj.set_value(adj.get_upper()) or False)
        return False

    def _finito(self, rc, testo, f_uscita, prodotti):
        self.stato = "fatto"
        self.finestra.in_corso(-1)
        self.b_ferma.hide(); self.avanz.hide()
        dur = int(time.time() - self.t0)
        fermato = self.esec is not None and self.esec.fermata
        self.pallino.set_markup('<span foreground="%s" size="large">●</span>' % COLORE["fatto"])
        self.motivo.set_text(_t("ia.stopped" if fermato else "ia.exit",
                                rc=rc, t="%d min %02d s" % (dur // 60, dur % 60)))
        dove, aperta = _etichetta_pratica()
        nomi = [x.get("file", "") if isinstance(x, dict) else str(x) for x in prodotti]
        nomi = [n for n in nomi if not n.startswith("ia/")]      # l'uscita e' gia' citata
        file_txt = ", ".join(nomi[:6]) + (" …" if len(nomi) > 6 else "")
        breve = ("ia/" + f_uscita.rsplit("/", 1)[-1]) if f_uscita else "-"
        self.reg.set_text(_t("ia.saved_prat" if aperta else "ia.saved_free",
                             f=breve, p=file_txt or "—"))
        self.reg.set_tooltip_text(f_uscita or "")
        self.reg.show()
        self.finestra.esito_comando(self.cmd, rc, testo, fermato)
        return False


class Assistente:
    def __init__(self):
        self.storia: list[dict] = []
        self.attivi = 0
        self.auto = True
        self.win, body = panel_window(_t("ia.title"), 1000, 780)

        # ---- intestazione: pratica, modalita', azioni
        testa = Gtk.Box(spacing=8)
        self.lab_prat = _lab("", "nxs-card-title", wrap=False)
        self.lab_prat.set_ellipsize(Pango.EllipsizeMode.END)
        testa.pack_start(self.lab_prat, True, True, 0)
        self.b_prat = icon_button(_t("ia.open_case"), "x-office-address-book-symbolic")
        self.b_prat.set_no_show_all(True)
        self.b_prat.connect("clicked", lambda _b: subprocess.Popen(
            ["nxs-pratiche"], start_new_session=True))
        testa.pack_start(self.b_prat, False, False, 0)
        self.b_modo = Gtk.MenuButton()
        self.b_modo.set_tooltip_text(_t("ia.mode_tip"))
        pop = Gtk.Popover()
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vb.set_border_width(10)
        self.radio = {}
        gruppo = None
        for m in config.MODI_ESECUZIONE:
            r = Gtk.RadioButton.new_with_label_from_widget(gruppo, _modo_testo(m))
            gruppo = gruppo or r
            r.connect("toggled", self._cambia_modo, m)
            d = _lab(_t("ia.mode_d." + m), "nxs-footer")
            d.set_margin_start(26); d.set_max_width_chars(52)
            vb.pack_start(r, False, False, 0); vb.pack_start(d, False, False, 0)
            self.radio[m] = r
        vb.show_all()
        pop.add(vb)
        self.b_modo.set_popover(pop)
        testa.pack_start(self.b_modo, False, False, 0)
        b_nuova = icon_button(_t("ia.new"), "document-new-symbolic")
        b_nuova.connect("clicked", lambda _b: self.nuova())
        testa.pack_start(b_nuova, False, False, 0)
        b_imp = icon_button(_t("ia.settings"), "emblem-system-symbolic")
        b_imp.connect("clicked", lambda _b: subprocess.Popen(
            ["nxs-control-center", "ia"], start_new_session=True))
        testa.pack_start(b_imp, False, False, 0)
        body.pack_start(testa, False, False, 0)
        self.lab_info = _lab("", "nxs-footer")
        body.pack_start(self.lab_info, False, False, 0)

        # ---- conversazione
        self.chat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.chat.set_border_width(6)
        self.sc = Gtk.ScrolledWindow()
        self.sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.sc.set_vexpand(True)
        self.sc.set_size_request(-1, 440)
        self.sc.add(self.chat)
        body.pack_start(self.sc, True, True, 0)

        # ---- domanda
        giu = Gtk.Box(spacing=8)
        self.voce = Gtk.Entry()
        self.voce.set_placeholder_text(_t("ia.ph"))
        self.voce.connect("activate", lambda _e: self.invia())
        giu.pack_start(self.voce, True, True, 0)
        self.b_invia = icon_button(_t("ia.send"), "mail-send-symbolic", primary=True)
        self.b_invia.connect("clicked", lambda _b: self.invia())
        giu.pack_start(self.b_invia, False, False, 0)
        b_fine = icon_button(_t("ia.end"), "media-playback-stop-symbolic")
        b_fine.set_tooltip_text(_t("ia.end_tip"))
        b_fine.connect("clicked", lambda _b: self.fine())
        giu.pack_start(b_fine, False, False, 0)
        body.pack_start(giu, False, False, 0)
        self.stato = _lab("", "nxs-footer", wrap=False)
        body.pack_start(self.stato, False, False, 0)

        self.aggiorna_testa()
        self._benvenuto()
        GLib.timeout_add_seconds(4, self._periodico)
        self.win.connect("delete-event", self._chiudi)
        self.win.show_all()
        self.voce.grab_focus()

    # ---- intestazione
    def aggiorna_testa(self):
        testo, aperta = _etichetta_pratica()
        self.lab_prat.set_text(testo)
        self.b_prat.set_visible(not aperta)
        modo = config.modo_esecuzione()
        self.b_modo.set_label(_t("ia.mode_btn", m=_modo_testo(modo)))
        r = self.radio[modo]
        if not r.get_active():
            self._muto = True
            r.set_active(True)
            self._muto = False
        cfg = config.load()
        be = cfg.get("backend", "off")
        if be == "off":
            info = _t("ia.off")
        elif be == "local":
            info = _t("ia.local_model", m=cfg["local"].get("model", ""))
        else:
            info = _t("ia.cloud_model", m=cfg["cloud"].get("model", "") or "cloud")
        self.lab_info.set_text(info)
        self.voce.set_sensitive(be != "off")
        self.b_invia.set_sensitive(be != "off")

    def _periodico(self):
        if not self.win.get_visible():
            return False
        self.aggiorna_testa()
        return True

    def _cambia_modo(self, r, modo):
        if getattr(self, "_muto", False) or not r.get_active():
            return
        try:
            config.imposta_modo(modo)
        except Exception:                  # noqa: BLE001
            return
        self.aggiorna_testa()
        for riga in self._righe():
            riga.valuta()

    def _righe(self):
        out = []

        def giro(w):
            if isinstance(w, RigaComando):
                out.append(w)
            elif isinstance(w, Gtk.Container):
                for c in w.get_children():
                    giro(c)
        giro(self.chat)
        return out

    # ---- messaggi
    def _scendi(self):
        def fai():
            adj = self.sc.get_vadjustment()
            adj.set_value(adj.get_upper())
            return False
        GLib.timeout_add(80, fai)

    def _mio(self, testo):
        box = Gtk.Box()
        lab = _lab(testo, "nxs-card", sel=True)
        lab.set_max_width_chars(70)
        box.pack_end(lab, False, False, 0)
        self.chat.pack_start(box, False, False, 0)
        box.show_all()
        self._scendi()

    def _ia(self, chi, testo, comandi=True):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.get_style_context().add_class("nxs-card")
        card.pack_start(_lab(chi, "nxs-key", wrap=False), False, False, 0)
        pos = 0
        for m in _BLOCCO.finditer(testo):
            prima = _pulito(testo[pos:m.start()])
            if prima:
                card.pack_start(_lab(prima, "nxs-val", sel=True), False, False, 0)
            blocco = "```\n" + m.group(1) + "```"
            for c in executor.extract_commands(blocco):
                if comandi:
                    card.pack_start(RigaComando(self, c), False, False, 0)
                else:
                    card.pack_start(_mono(c), False, False, 0)
            pos = m.end()
        resto = _pulito(testo[pos:])
        if resto:
            card.pack_start(_lab(resto, "nxs-val", sel=True), False, False, 0)
        self.chat.pack_start(card, False, False, 0)
        card.show_all()
        self._scendi()

    def _benvenuto(self):
        modo = config.modo_esecuzione()
        self._ia(_t("ia.who"), _t("ia.hello") + "\n\n" + _t("ia.hello_" + ("off" if modo == "spenta" else "on")),
                 comandi=False)

    # ---- domande
    def invia(self, testo=None, interna=False):
        q = (testo if testo is not None else self.voce.get_text()).strip()
        if not q:
            return
        if not interna:
            self.voce.set_text("")
            self._mio(q)
            self.auto = True
        self.voce.set_sensitive(False); self.b_invia.set_sensitive(False)
        self.stato.set_text(_t("ia.thinking"))

        def lavora():
            try:
                r = agent.ask(q, self.storia)
                GLib.idle_add(self._risposta, q, r, None)
            except backend.AIError as ex:
                GLib.idle_add(self._risposta, q, None, str(ex))
            except Exception as ex:        # noqa: BLE001
                GLib.idle_add(self._risposta, q, None, str(ex))
        threading.Thread(target=lavora, daemon=True).start()

    def _risposta(self, q, r, err):
        self.voce.set_sensitive(True); self.b_invia.set_sensitive(True)
        self.stato.set_text("")
        if err:
            self._ia(_t("ia.who"), "⚠ " + err, comandi=False)
            return False
        self.storia += [{"role": "user", "content": q}, {"role": "assistant", "content": r}]
        self.storia = self.storia[-14:]
        self._ia(_t("ia.who"), r)
        self.voce.grab_focus()
        return False

    def esito_comando(self, cmd, rc, testo, fermato):
        """Rimanda l'uscita all'IA: riassunto e passo successivo (solo testo)."""
        coda = testo[-3000:]
        msg = ("Ho eseguito `%s` (uscita %s%s). Uscita (ultime righe):\n%s\n\n"
               "Riassumi in poche righe cosa e' emerso e proponi il passo successivo."
               % (cmd, rc, ", interrotto da me" if fermato else "", coda))
        if self.auto and config.load().get("backend", "off") != "off":
            self.invia(msg, interna=True)
        else:
            self.storia.append({"role": "user", "content": msg[:3500]})

    def in_corso(self, delta):
        self.attivi = max(0, self.attivi + delta)

    def nuova(self):
        for r in self._righe():
            if r.stato == "corso":
                r.ferma()
        for c in self.chat.get_children():
            c.destroy()
        self.storia = []
        self.auto = True
        self._benvenuto()

    def fine(self):
        """Chiude il giro: ferma i comandi in corso e i suggerimenti automatici."""
        self.auto = False
        for r in self._righe():
            if r.stato == "corso":
                r.ferma()
        self._ia(_t("ia.who"), _t("ia.ended"), comandi=False)

    def _chiudi(self, *_a):
        for r in self._righe():
            if r.stato == "corso":
                r.ferma()
        return False


def open_assistente(_btn=None):
    a = Assistente()
    return a.win


def main(_argv=None):
    a = Assistente()
    a.win.connect("destroy", Gtk.main_quit)
    Gtk.main()
    return 0
