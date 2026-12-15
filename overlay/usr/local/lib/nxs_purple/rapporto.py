# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Esito del Purple team: capitolo per la relazione + esporto delle regole.

capitolo_html(lingua) -> frammento HTML «Copertura dei rilevamenti», agganciato
dalla relazione di pentest (nxs_relazione.report). esporta_regole() scrive un
file di testo con le regole mancanti (riferimenti Sigma + Suricata) da
consegnare al SOC. Solo stdlib.
"""
from __future__ import annotations

import datetime as _dt
import html
from pathlib import Path

from . import model as M


def _T(lingua):
    try:
        from nxs_relazione.report import _Testi
        return _Testi(lingua)
    except Exception:                                   # noqa: BLE001
        return lambda k, **kw: k


def e(x):
    return html.escape(str(x if x is not None else ""))


_COL = {"ok": "#1a5a3a", "parziale": "#5a4010", "no": "#5a1a30"}


def _nome(tid, T):
    n = T("pu.tec.%s" % tid)
    return n if n != "pu.tec.%s" % tid else tid


def capitolo_html(lingua="it", numero="8"):
    """Frammento HTML del capitolo (vuoto se non c'e' un esercizio)."""
    T = _T(lingua)
    c = M.config()
    scelte = c.get("scelte", [])
    if not scelte:
        return ""
    cov = M.copertura()
    ver = M.stato().get("verifiche", {})
    out = ["<h2>%s. %s</h2>" % (numero, e(T("pu.rep.title")))]
    out.append("<p>%s</p>" % e(T("pu.rep.intro")))
    # riepilogo
    out.append("<p><b>%s</b></p>" % e(T("pu.rep.summary",
               ok=cov["ok"], mez=cov["parziale"], no=cov["no"], perc=cov["perc"])))
    if cov["tempo_medio_s"] is not None:
        out.append("<p>%s</p>" % e(T("pu.rep.avg", s=cov["tempo_medio_s"])))
    # tabella per tecnica
    righe = []
    for tid in scelte:
        t = M.tecnica(tid)
        v = ver.get(tid, {})
        es = v.get("esito")
        et = T("pu.res.%s" % es) if es in ("ok", "parziale", "no") else T("pu.res.none")
        col = _COL.get(es, "#333")
        dopo = ("%s s" % v["dopo_s"]) if isinstance(v.get("dopo_s"), (int, float)) else "—"
        reg = v.get("regola") or (v.get("nota") or "—")
        righe.append("<tr><td>%s<br><span class='k'>%s</span></td>"
                     "<td><span class='g' style='background:%s'>%s</span></td>"
                     "<td>%s</td><td>%s</td></tr>"
                     % (e(_nome(tid, T)), e(t["att"]), col, e(et), e(dopo), e(reg)))
    out.append("<table><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr>%s</table>"
               % (e(T("pu.rep.col.tec")), e(T("pu.rep.col.res")),
                  e(T("pu.rep.col.when")), e(T("pu.rep.col.rule")), "".join(righe)))
    # regole mancanti
    if cov["mancanti"]:
        out.append("<h3>%s</h3>" % e(T("pu.rep.missing")))
        voci = []
        for m in cov["mancanti"]:
            reg = m["sigma"] + m["suricata"]
            voci.append("<li><b>%s</b> (%s) → %s</li>"
                        % (e(_nome(m["id"], T)), e(m["att"]), e("; ".join(reg) or "—")))
        out.append("<ul>%s</ul>" % "".join(voci))
    return "\n".join(out)


def esporta_regole(dest=None):
    """Scrive l'elenco delle regole mancanti (riferimenti) da consegnare al SOC.
    Ritorna il percorso del file, o None se non c'e' nulla da esportare."""
    cov = M.copertura()
    if not cov["mancanti"]:
        return None
    try:
        from nxs_i18n import _load
        d = _load("it")
    except Exception:                                   # noqa: BLE001
        d = {}

    def nome(tid):
        return d.get("pu.tec.%s" % tid, tid)
    oggi = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    rows = ["# NexusSec OS - Purple team - regole di rilevamento mancanti",
            "# Generato il %s. Riferimenti alle regole libere (SigmaHQ, Emerging" % oggi,
            "# Threats Open): vanno abilitate/affinate nel SIEM e nella sonda di rete.",
            ""]
    for m in cov["mancanti"]:
        rows.append("[%s] %s  (esito: %s)" % (m["att"], nome(m["id"]), m["esito"]))
        for r in m["sigma"]:
            rows.append("    Sigma   : %s" % r)
        for r in m["suricata"]:
            rows.append("    Suricata: %s" % r)
        rows.append("")
    dest = Path(dest) if dest else (M.cartella() / "regole-mancanti.txt")
    dest.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return str(dest)


def genera(lingua="it"):
    """Pagina HTML autonoma col solo capitolo (per salvarlo da solo)."""
    try:
        from nxs_relazione.report import _css
        css = _css()
    except Exception:                                   # noqa: BLE001
        css = ""
    corpo = capitolo_html(lingua, numero="1") or "<p>—</p>"
    T = _T(lingua)
    return ("<!DOCTYPE html><html lang='%s'><head><meta charset='utf-8'><title>%s</title>"
            "<style>%s</style></head><body>%s</body></html>"
            % (lingua, e(T("pu.rep.title")), css, corpo))


def salva(lingua="it", dest=None):
    dest = Path(dest) if dest else (M.cartella() / ("purple-%s.html"
            % _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
    dest.write_text(genera(lingua), encoding="utf-8")
    try:
        from nxs_profiles import registro
        registro.annota("purple-rapporto", file=str(dest),
                        sha256=registro.sha256_file(dest), copertura=M.copertura()["perc"])
    except Exception:                                   # noqa: BLE001
        pass
    return str(dest)
