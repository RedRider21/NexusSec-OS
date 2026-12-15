# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Verbale di acquisizione e ricevuta di consegna dei casi certificabili.

HTML autonomo (stesso stile della relazione del caso), da stampare in PDF.
Come la relazione, SEMPRE in italiano: e' un atto destinato a uffici e
tribunali italiani. Chi lo legge deve sapere chi, quando, dove, come e con
quali strumenti; la catena completa e verificabile e' nel pacchetto.
"""
from __future__ import annotations

import html
import os
import time

from nxs_case import certifica, model
from nxs_case.report import _CSS


def _e(x):
    return html.escape(str(x if x is not None else "-"))


def _tab(righe):
    return "<table>%s</table>" % "".join(
        "<tr><td class='k'>%s</td><td>%s</td></tr>" % (_e(k), _e(v)) for k, v in righe)


def _cartella(caso, sotto=""):
    d = os.path.join(caso.dir, "certificazione", sotto) if sotto else os.path.join(caso.dir, "certificazione")
    os.makedirs(d, exist_ok=True)
    return d


def _strumenti():
    righe = []
    for prog in ("ewfacquire", "ewfverify", "mmls", "fls", "openssl", "sha256sum"):
        if model.have(prog):
            righe.append((prog, model.versione(prog) or "presente"))
    try:
        rel = open("/etc/nexussec-release", encoding="utf-8").read().strip()
    except OSError:
        rel = "NexusSec OS"
    righe.insert(0, ("Sistema", rel))
    return righe


def genera(caso, lingua=None):
    """HTML del verbale (testo)."""
    m = caso.meta
    cfg = m.get("certificabile") or {}
    voci = certifica.voci(caso)
    ver = certifica.verifica(caso)
    p = ["<!doctype html><html lang='it'><head><meta charset='utf-8'>",
         "<meta name='viewport' content='width=device-width,initial-scale=1'>",
         "<title>Verbale di acquisizione — %s</title><style>%s</style></head><body><div class='wrap'>"
         % (_e(m.get("nome")), _CSS),
         "<h1>Verbale delle operazioni tecniche — %s</h1>" % _e(m.get("nome")),
         "<p class='sub'>Redatto il %s (UTC) con NexusSec OS · caso certificabile dall'apertura</p>"
         % _e(certifica.ora_utc())]
    p.append("<h2>Incarico e operatore</h2>")
    p.append(_tab([
        ("Operatore", m.get("operatore")),
        ("Qualifica / ruolo", cfg.get("qualifica") or "-"),
        ("Incarico / riferimento", m.get("riferimento") or "-"),
        ("Luogo", cfg.get("luogo") or "-"),
        ("Presenti", cfg.get("presenti") or "-"),
        ("Apertura del caso (UTC)", m.get("aperto")),
        ("Chiusura del caso (UTC)", m.get("chiuso") or "caso ancora aperto"),
    ]))
    if m.get("note"):
        p.append("<div class='nota'>%s</div>" % _e(m["note"]))

    p.append("<h2>Strumenti utilizzati</h2>")
    p.append(_tab(_strumenti()))

    p.append("<h2>Garanzie di integrita'</h2>")
    p.append(_tab([
        ("Catena di custodia", "%d voci, ognuna con l'impronta SHA-256 della precedente" % len(voci)),
        ("Firma", "Ed25519, chiave della postazione %s (chiave pubblica nel pacchetto)" % (cfg.get("chiave") or "-")),
        ("Marche temporali", ("RFC 3161 (%s): %d in attesa" % (cfg.get("tsa_url"), len(ver["attesa"])))
         if cfg.get("tsa") else "non richieste (ora del sistema)"),
        ("Esito della verifica", "CATENA INTEGRA" if ver["ok"] else "PROBLEMI: %d" % len(ver["problemi"])),
    ]))
    for n, _c, testo in ver["problemi"]:
        p.append("<div class='nota'>Voce %s: %s</div>" % (_e(n or "-"), _e(testo)))

    p.append("<h2>Operazioni in ordine cronologico</h2>")
    righe = ["<tr><th>N.</th><th>Ora (UTC)</th><th>Operazione</th><th>Dettagli</th><th>Impronte</th></tr>"]
    for v in voci:
        imp = "<br>".join("%s<br><span class='mono'>%s</span>" % (_e(f["nome"]), _e(f["sha256"]))
                          for f in v.get("file", []))
        righe.append("<tr><td>%d</td><td class='mono'>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                     % (v["n"], _e(v["utc"]), _e(v["azione"]), _e(v["dettagli"]), imp))
    p.append("<table>%s</table>" % "".join(righe))

    if os.path.isdir(os.path.join(caso.dir, "preliminare")):
        p.append("<div class='nota'>Il caso contiene un'<b>attivita' preliminare documentata</b> "
                 "svolta prima dell'apertura di questo caso (cartella preliminare/): e' riportata "
                 "con le sue impronte ma <b>non e' certificata</b>.</div>")

    p.append("<h2>Firme</h2>")
    p.append("<table><tr><td style='height:70px'>L'operatore<br><br>____________________</td>"
             "<td>I presenti<br><br>____________________</td></tr></table>")
    p.append("<footer>NexusSec aiuta a rispettare ISO/IEC 27037 e L. 48/2008; la validita' come "
             "prova e' valutata dal giudice. Verifica indipendente: COME-VERIFICARE.txt nel pacchetto."
             "</footer></div></body></html>")
    return "\n".join(p)


def salva(caso, lingua=None):
    dest = os.path.join(_cartella(caso), "verbale-acquisizione-%s.html" % time.strftime("%Y%m%d-%H%M%S"))
    with open(dest, "w", encoding="utf-8") as f:
        f.write(genera(caso, lingua))
    return dest


def ricevuta(caso, da, a, reperti, motivo="", lingua=None):
    """Ricevuta di consegna da stampare e firmare a mano."""
    m = caso.meta
    ora = certifica.ora_utc()
    p = ["<!doctype html><html lang='it'><head><meta charset='utf-8'>",
         "<title>Ricevuta di consegna</title><style>%s</style></head><body><div class='wrap'>" % _CSS,
         "<h1>Ricevuta di consegna di reperti</h1>",
         "<p class='sub'>Caso: %s · riferimento: %s</p>" % (_e(m.get("nome")), _e(m.get("riferimento") or "-")),
         _tab([("Data e ora (UTC)", ora), ("Consegna", da), ("Riceve", a), ("Motivo", motivo or "-")]),
         "<h2>Reperti consegnati</h2>",
         "<table>%s</table>" % "".join("<tr><td>%d</td><td>%s</td></tr>" % (i, _e(r))
                                     for i, r in enumerate(reperti, 1)),
         "<p>Chi riceve dichiara di aver ricevuto i reperti sopra elencati, integri e con i sigilli "
         "indicati, e ne assume la custodia da questo momento.</p>",
         "<table><tr><td style='height:80px'>Chi consegna (%s)<br><br>____________________</td>"
         "<td>Chi riceve (%s)<br><br>____________________</td></tr></table>" % (_e(da), _e(a)),
         "<footer>Registrata nella catena di custodia del caso. Dopo la firma, allegare la scansione "
         "al caso (pulsante «Allega»).</footer></div></body></html>"]
    dest = os.path.join(_cartella(caso, "consegne"), "ricevuta-%s.html" % time.strftime("%Y%m%d-%H%M%S"))
    with open(dest, "w", encoding="utf-8") as f:
        f.write("\n".join(p))
    os.chmod(dest, 0o400)
    return dest
