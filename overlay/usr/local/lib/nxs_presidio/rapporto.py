# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Presidio NIS2 - rapporto per la direzione e per l'audit (HTML autonomo).

In italiano come le bozze: e' un documento di conformita' a una norma italiana.
I testi dei controlli si prendono dal dizionario italiano di nxs_i18n (stessa
fonte dell'interfaccia: una frase si corregge in un posto solo).
"""
from __future__ import annotations

import html
from datetime import timedelta

from nxs_presidio import misure, model, notifiche

try:
    from nxs_i18n import _load as _carica
    _IT = _carica("it")
except Exception:                 # noqa: BLE001
    _IT = {}

LIV = {"urgente": "urgente", "migliorare": "da migliorare", "ok": "superato"}
COL = {"urgente": "#c4003a", "migliorare": "#a86a00", "ok": "#127a46"}
RISP = {"si": "sì", "parte": "in parte", "no": "no", "nonso": "non so"}


def testo(k, parte="t", **kw):
    s = _IT.get("pr.%s.%s" % (k, parte), k)
    try:
        return s.format(**kw) if kw else s
    except (KeyError, IndexError, ValueError):
        return s


def e(x):
    return html.escape(str(x if x is not None else ""))


def _tab(intest, righe):
    return ("<table><tr>" + "".join("<th>%s</th>" % e(h) for h in intest) + "</tr>" +
            "".join("<tr>" + "".join("<td>%s</td>" % c for c in r) + "</tr>" for r in righe) + "</table>")


def _liv(l):
    return "<b style='color:%s'>%s</b>" % (COL.get(l, "#333"), LIV.get(l, l))


def genera(ente):
    c = model.controlli(ente)
    risp = model.autovalutazione(ente)
    per = model.perimetro(ente)
    tutti = (c.get("esiti", []) + misure.esiti(risp) +
             [dict(x, k="p." + x["k"]) for x in per.get("esiti", [])])
    tutti = [dict(x, k=("c." + x["k"]) if not x["k"].startswith(("q.", "p.")) else x["k"]) for x in tutti]
    cnt = model.conteggi(tutti)
    oggi = model.adesso()
    parti = []
    parti.append("<h1>Presidio NIS2 — rapporto sulle misure di sicurezza</h1>"
                 "<p><b>%s</b> · soggetto %s · settore: %s · referente: %s<br>Rapporto del %s</p>"
                 % (e(ente.get("nome")), e(ente.get("tipo")), e(ente.get("settore") or "—"),
                    e(ente.get("referente") or "—"), model.locale(model.iso())))
    parti.append("<p class='nota'>Strumento di aiuto: non sostituisce la valutazione di un consulente né gli "
                 "obblighi verso ACN. I codici (es. PR.DS-11) sono le sottocategorie del Framework nazionale "
                 "richiamate dalle specifiche di base ACN (determinazione n. 379907/2025): verificare i requisiti "
                 "sul testo ufficiale.</p>")
    parti.append("<h2>Sintesi</h2>" + _tab(["Dispositivi in rete", "Superati", "Da migliorare", "Urgenti"],
                 [[e(c.get("dispositivi", "—")), e(cnt.get("ok", 0)), e(cnt.get("migliorare", 0)),
                   e(cnt.get("urgente", 0))]]))
    # stesso problema in piu' posti (es. 15 domini simili): una riga sola
    gruppi = {}
    for x in tutti:
        if x["livello"] == "ok":
            continue
        g = gruppi.setdefault((x["k"], x["livello"]), dict(x, dove=[]))
        d = x["dove"] if isinstance(x["dove"], list) else [x["dove"]]
        g["dove"].extend(v for v in d if v and v not in g["dove"])
    piano = sorted(gruppi.values(), key=lambda x: x["livello"] != "urgente")
    parti.append("<h2>Piano di rimedio (proposta)</h2>" + (_tab(
        ["Esito", "Cosa", "Dove", "Misura", "Entro", "Come rimediare"],
        [[_liv(x["livello"]), e(testo(x["k"])), e(", ".join(x["dove"]) if isinstance(x["dove"], list) else x["dove"]),
          e(x.get("misura", "")),
          model.locale(oggi + timedelta(days=7 if x["livello"] == "urgente" else 90), False),
          e(testo(x["k"], "r"))] for x in piano]) if piano else "<p>Nessuna azione aperta.</p>"))
    righe = []
    for qid, cod, _p in misure.DOMANDE:
        r = risp.get(qid)
        righe.append([e(cod), e(misure.funzione(cod)), e(testo("q." + qid)), e(RISP.get(r, "senza risposta"))])
    fatte, tot = misure.completezza(risp)
    parti.append("<h2>Autovalutazione (%d di %d risposte)</h2>" % (fatte, tot) +
                 _tab(["Misura", "Funzione", "Domanda", "Risposta"], righe))
    if c.get("utc"):
        parti.append("<h2>Controlli sulla rete locale (%s)</h2><p>Reti: %s</p>"
                     % (model.locale(c["utc"]), e(", ".join(c.get("reti", [])))) +
                     _tab(["Esito", "Controllo", "Dove", "Misura"],
                          [[_liv(x["livello"]), e(testo("c." + x["k"])), e(", ".join(x["dove"])), e(x["misura"])]
                           for x in c.get("esiti", [])]))
        parti.append("<h2>Inventario dei dispositivi (ID.AM-01)</h2>" + _tab(
            ["Indirizzo", "Nome", "MAC", "Tipo", "Porte aperte", "Servizio web"],
            [[e(d["ip"]), e(d.get("nome")), e(d.get("mac")), e(d.get("tipo")),
              e(" ".join(map(str, d.get("porte", [])))), e(d.get("titolo") or d.get("server") or "")]
             for d in c.get("inventario", [])]))
    if per.get("utc"):
        parti.append("<h2>Perimetro esposto su Internet (%s)</h2><p>Domini: %s</p>"
                     % (model.locale(per["utc"]), e(", ".join(per.get("domini", [])))) +
                     _tab(["Esito", "Cosa", "Dove", "Dettaglio"],
                          [[_liv(x["livello"]), e(testo("p." + x["k"])), e(x["dove"]), e(x.get("extra", ""))]
                           for x in per.get("esiti", [])]))
    st = model.storico(ente)[-12:]
    if st:
        parti.append("<h2>Storico dei controlli</h2>" + _tab(
            ["Quando", "Dispositivi", "Urgenti", "Da migliorare", "Superati"],
            [[model.locale(s.get("utc")), e(s.get("dispositivi")), e(s.get("urgente", 0)),
              e(s.get("migliorare", 0)), e(s.get("ok", 0))] for s in reversed(st)]))
    inc = model.incidenti(ente)
    if inc:
        righe = []
        for i in inc:
            inv = i.get("inviati", {})
            righe.append([e(i["id"]), model.locale(i.get("rilevato")), e(i.get("descrizione")),
                          e(", ".join("%s %s" % (k, model.locale(v)) for k, v in inv.items()) or "nessun invio annotato"),
                          e(notifiche.valuta_gdpr(i.get("gdpr", {}))[0])])
        parti.append("<h2>Incidenti</h2>" + _tab(["Incidente", "Rilevato", "Descrizione", "Invii", "GDPR"], righe))
    v = model.violazioni(ente)
    parti.append("<h2>Registro delle violazioni di dati personali</h2><p>%d voci · catena %s</p>"
                 % (len(v), "integra" if model.verifica_violazioni(ente) else "<b style='color:#c4003a'>ALTERATA</b>"))
    doc = ("<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'><title>Presidio NIS2 — %s</title><style>"
           "body{font-family:DejaVu Sans,Arial,sans-serif;max-width:1000px;margin:24px auto;color:#111;font-size:13px}"
           "h1{font-size:21px}h2{font-size:16px;margin-top:24px;border-bottom:1px solid #999}"
           "table{border-collapse:collapse;width:100%%}th,td{border:1px solid #bbb;padding:5px;text-align:left;"
           "vertical-align:top}th{background:#f2f2f2}.nota{font-size:12px;color:#444;border:1px solid #ccc;padding:8px}"
           "</style></head><body>%s</body></html>" % (e(ente.get("nome")), "".join(parti)))
    p = model.rapporti_dir(ente) / ("rapporto-%s.html" % model.timestamp())
    p.write_text(doc, encoding="utf-8")
    model.registra("presidio-rapporto", ente=ente.get("nome"), file=str(p))
    return p
