# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Presidio NIS2 - incidenti, valutazioni e bozze delle notifiche.

Riferimenti (da verificare sempre sul testo ufficiale):
  - D.Lgs. 138/2024 art. 25: preallarme senza ingiustificato ritardo e comunque
    entro 24 ore da quando si e' venuti a conoscenza dell'incidente
    significativo; notifica entro 72 ore; relazione finale entro un mese dalla
    trasmissione della notifica. Si inviano a CSIRT Italia dai servizi di ACN.
  - Specifiche di base ACN (determinazione n. 379907/2025): incidenti
    significativi di base IS-1..IS-3 per i soggetti importanti, IS-1..IS-4 per
    gli essenziali.
  - GDPR art. 33 (notifica al Garante entro 72 ore, salvo rischio improbabile),
    art. 34 (comunicazione agli interessati se il rischio e' elevato),
    art. 33.5 (ogni violazione va documentata, anche se non notificata).

Il Presidio NON invia nulla: prepara bozze che la persona controlla e invia dai
canali ufficiali. Le bozze sono in italiano perche' destinate ad autorita'
italiane.
"""
from __future__ import annotations

import html

from nxs_presidio import model

# chiave, solo per soggetti essenziali
SIGNIFICATIVO = [("is1", False), ("is2", False), ("is3", False), ("is4", True)]

GDPR_DOMANDE = ("dati", "cifrati", "particolari", "molti", "contenuta")


def significativo(ente, risposte):
    """True / False / None (non ancora valutato)."""
    vale = [k for k, solo_ess in SIGNIFICATIVO if not solo_ess or ente.get("tipo") == "essenziale"]
    if not any(k in risposte for k in vale):
        return None
    return any(risposte.get(k) for k in vale)


def valuta_gdpr(r):
    """Ritorna (esito, scadenza_garante, interessati):
    esito in nessuno | improbabile | rischio | elevato | incompleto."""
    if "dati" not in r:
        return "incompleto", False, False
    if not r.get("dati"):
        return "nessuno", False, False
    if r.get("cifrati"):
        return "improbabile", False, False
    if r.get("particolari") or r.get("molti"):
        return "elevato", True, True
    if r.get("contenuta"):
        return "rischio", True, False
    return "rischio", True, False


def _riga(k, v):
    v = v if v not in (None, "") else "[da compilare]"
    return "<tr><th>%s</th><td>%s</td></tr>" % (html.escape(k), html.escape(str(v)).replace("\n", "<br>"))


_CSS = ("body{font-family:DejaVu Sans,Arial,sans-serif;max-width:820px;margin:24px auto;color:#111;"
        "line-height:1.45}h1{font-size:20px}h2{font-size:16px;margin-top:22px;border-bottom:1px solid #999}"
        "table{border-collapse:collapse;width:100%}th,td{border:1px solid #bbb;padding:6px;vertical-align:top;"
        "text-align:left}th{width:34%;background:#f2f2f2}.nota{font-size:12px;color:#555;border:1px solid #ccc;"
        "padding:8px;margin:12px 0}@media print{.nota{display:none}}")

TITOLI = {
    "preallarme": "Preallarme a CSIRT Italia (entro 24 ore)",
    "notifica": "Notifica di incidente a CSIRT Italia (entro 72 ore)",
    "finale": "Relazione finale sull'incidente (entro un mese dalla notifica)",
    "garante": "Notifica di violazione dei dati personali al Garante (art. 33 GDPR)",
}


def bozza(ente, inc, tipo):
    """Scrive la bozza HTML nella cartella dell'ente e ritorna il percorso."""
    sc = dict(model.scadenze(inc))
    righe_ente = [_riga("Soggetto", ente.get("nome")),
                  _riga("Categoria NIS2", "soggetto " + ente.get("tipo", "")),
                  _riga("Settore", ente.get("settore")),
                  _riga("Punto di contatto", ente.get("referente"))]
    righe_inc = [_riga("Identificativo interno", inc["id"]),
                 _riga("Venuti a conoscenza il", model.locale(inc.get("rilevato")) + " (ora locale)"),
                 _riga("Descrizione", inc.get("descrizione")),
                 _riga("Sistemi e servizi coinvolti", inc.get("sistemi"))]
    corpo = []
    if tipo in ("preallarme", "notifica", "finale"):
        sig = inc.get("significativo", {})
        crit = [k.upper().replace("IS", "IS-") for k, solo in SIGNIFICATIVO
                if sig.get(k) and (not solo or ente.get("tipo") == "essenziale")]
        corpo.append("<h2>Incidente</h2><table>" + "".join(righe_inc) +
                     _riga("Criteri di incidente significativo", ", ".join(crit) or None) + "</table>")
        corpo.append("<h2>Preallarme</h2><table>" +
                     _riga("Si sospetta un atto illegittimo o malevolo?", inc.get("malevolo")) +
                     _riga("Può avere un impatto transfrontaliero?", inc.get("transfrontaliero")) + "</table>")
        if tipo in ("notifica", "finale"):
            corpo.append("<h2>Notifica</h2><table>" +
                         _riga("Valutazione iniziale: gravità e impatto", inc.get("gravita")) +
                         _riga("Indicatori di compromissione", inc.get("indicatori")) + "</table>")
        if tipo == "finale":
            corpo.append("<h2>Relazione finale</h2><table>" +
                         _riga("Descrizione dettagliata, gravità e impatto", None) +
                         _riga("Tipo di minaccia o causa di fondo", inc.get("causa")) +
                         _riga("Misure di attenuazione adottate e in corso", inc.get("misure")) +
                         _riga("Impatto transfrontaliero", inc.get("transfrontaliero")) + "</table>")
    else:
        g = inc.get("gdpr", {})
        esito, _s, interessati = valuta_gdpr(g)
        corpo.append("<h2>Violazione</h2><table>" + "".join(righe_inc) +
                     _riga("Dati cifrati o resi incomprensibili", "sì" if g.get("cifrati") else "no") +
                     _riga("Categorie particolari o dati di minori", "sì" if g.get("particolari") else "no") +
                     _riga("Categorie e numero approssimativo di interessati", inc.get("interessati")) +
                     _riga("Categorie e numero approssimativo di registrazioni", None) +
                     _riga("Responsabile della protezione dei dati (contatto)", ente.get("dpo")) +
                     _riga("Probabili conseguenze", None) +
                     _riga("Misure adottate o proposte", inc.get("misure")) +
                     _riga("Comunicazione agli interessati (art. 34)",
                           "necessaria (rischio elevato)" if interessati else "non necessaria secondo la valutazione") +
                     "</table>")
    nota = ("<div class='nota'>Bozza preparata da NexusSec Presidio il %s. Controlla e completa i campi "
            "[da compilare], poi inviala tu dal canale ufficiale (%s). Questa nota non viene stampata.</div>"
            % (model.locale(model.iso()),
               "procedura telematica del Garante" if tipo == "garante" else "servizi di ACN per CSIRT Italia"))
    termine = sc.get(tipo)
    doc = ("<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'><title>%s</title><style>%s</style>"
           "</head><body><h1>%s</h1>%s<p><b>Termine:</b> %s (ora locale)</p><h2>Soggetto</h2><table>%s</table>%s"
           "</body></html>" % (html.escape(TITOLI[tipo]), _CSS, html.escape(TITOLI[tipo]), nota,
                               model.locale(termine) if termine else "—", "".join(righe_ente), "".join(corpo)))
    p = model.rapporti_dir(ente) / ("%s-%s-%s.html" % (inc["id"], tipo, model.timestamp()))
    p.write_text(doc, encoding="utf-8")
    model.registra("presidio-bozza", ente=ente.get("nome"), incidente=inc["id"], tipo=tipo, file=str(p))
    return p
