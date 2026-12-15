# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Relazione di penetration test: un file HTML autonomo (si stampa in PDF).

Lingua a scelta fra le 5 della distro (etichette e testi delle regole da
nxs_i18n, chiavi rl.*); i testi che arrivano dagli strumenti restano come sono.
Ogni reperto porta con se' le fonti con l'impronta SHA-256: chi riceve la
relazione puo' riverificarle. La relazione stessa finisce nel registro degli
incarichi con la sua impronta.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import html
import os
import re

from nxs_relazione import model as M

COLORI = {"critica": "#8b0030", "alta": "#c4003a", "media": "#b06a00", "bassa": "#2a6fb0", "info": "#5d6b78"}
GIORNI = {"critica": 7, "alta": 30, "media": 90, "bassa": 180}


class _Testi:
    def __init__(self, lingua):
        self.lingua = lingua
        try:
            from nxs_i18n import _load
            self.d, self.it = _load(lingua), _load("it")
        except Exception:                               # noqa: BLE001
            self.d, self.it = {}, {}

    def __call__(self, k, **kw):
        s = self.d.get(k) or self.it.get(k) or k
        try:
            return s.format(**kw) if kw else s
        except (KeyError, IndexError, ValueError):
            return s


def e(x):
    return html.escape(str(x if x is not None else ""))


def _rif(r):
    if re.match(r"^CVE-\d{4}-\d+$", r, re.I):
        return "<a href='https://nvd.nist.gov/vuln/detail/%s'>%s</a>" % (e(r.upper()), e(r.upper()))
    if r.startswith(("http://", "https://")):
        return "<a href='%s'>%s</a>" % (e(r), e(r[:90]))
    return e(r)


def titolo(r, T):
    if r["titolo"]:
        return r["titolo"]
    return T("rl.r.%s.t" % r["regola"])


def rimedio(r, T):
    if r["rimedio"]:
        return r["rimedio"]
    k = "rl.r.%s.r" % r["regola"]
    if T(k) != k:
        return T(k)
    if r["regola"].startswith("cve-"):
        return T("rl.fix_cve")
    return T("rl.fix_generic")


def _css():
    return """
body{font:14px/1.5 "DejaVu Sans",system-ui,sans-serif;color:#1b2430;max-width:1000px;margin:24px auto;padding:0 20px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 10px;border-bottom:2px solid #1b2430;padding-bottom:4px}
h3{font-size:15px;margin:0 0 6px}.sub{color:#5d6b78}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:13px}th,td{border:1px solid #cdd5dd;padding:5px 8px;text-align:left;vertical-align:top}
th{background:#eef2f5}.g{display:inline-block;padding:1px 8px;border-radius:10px;color:#fff;font-size:12px;font-weight:bold}
.box{display:flex;gap:10px;margin:12px 0}.box div{flex:1;border-radius:8px;color:#fff;padding:10px;text-align:center}
.box b{display:block;font-size:26px}.rep{border:1px solid #cdd5dd;border-left-width:6px;border-radius:6px;padding:10px 14px;margin:12px 0;page-break-inside:avoid}
pre{background:#f4f6f8;border:1px solid #dde3e8;padding:8px;white-space:pre-wrap;word-break:break-all;font-size:12px;margin:4px 0}
.k{color:#5d6b78;font-size:12px}.nota{background:#fff6e0;border-left:4px solid #d98a00;padding:6px 10px}
code{font-size:12px}a{color:#0b57a8}
@media print{a{color:#1b2430;text-decoration:none}h2{page-break-after:avoid}}
"""


def _attivita(dal, al):
    try:
        from nxs_profiles import registro
    except Exception:                                   # noqa: BLE001
        return [], [], (False, ["registro non disponibile"])
    lanci, fuori = [], []
    for v in registro.voci():
        if "errore" in v:
            continue
        giorno = (v.get("utc") or "")[:10]
        if (dal and giorno < dal.isoformat()) or (al and giorno > al.isoformat()):
            continue
        if v.get("evento") == "fine":
            lanci.append(v)
        elif v.get("evento") == "fuori-perimetro":
            fuori.append(v)
    return lanci, fuori, registro.verifica()


def genera(lingua="it", cartella=None, dal=None, al=None, includi_info=True):
    """Ritorna (html, dati) della relazione."""
    T = _Testi(lingua)
    rac = M.raccogli(cartella, dal, al)
    rev = M.revisione()
    try:
        from nxs_profiles import perimetro as P
        per = P.carica()
        imp_per = P.impronta(per)
    except Exception:                                   # noqa: BLE001
        per, imp_per = {}, ""
    tutti = M.ordina(rac.reperti.values())
    falsi = [r for r in tutti if rev.get(r["id"], {}).get("stato") == "falso"]
    validi = [r for r in tutti if r not in falsi and (includi_info or r["gravita"] != "info")]
    cnt = M.conteggi(validi)
    for i, r in enumerate(validi, 1):
        r["codice"] = "R-%03d" % i
    oggi = _dt.datetime.now()
    parti = []

    # ---- copertina
    parti.append("<h1>%s</h1><p class='sub'>%s</p>" % (e(T("rl.title")), e(T("rl.subtitle"))))
    righe = [(T("pe.f.job"), per.get("incarico")), (T("pe.f.client"), per.get("committente")),
             (T("pe.f.auth"), per.get("autorizzato_da")), (T("pe.f.ref"), per.get("riferimento")),
             (T("rl.period"), " → ".join(x for x in (per.get("dal"), per.get("al")) if x)),
             (T("rl.date"), oggi.strftime("%d/%m/%Y %H:%M")), (T("rl.scope_hash"), imp_per[:32])]
    try:
        versione = open("/etc/nexussec-release").read().strip()
    except OSError:
        versione = ""
    if versione:
        righe.append((T("rl.made_with"), "NexusSec OS " + versione))
    parti.append("<table>" + "".join("<tr><th style='width:28%%'>%s</th><td>%s</td></tr>" % (e(k), e(v or "—"))
                                       for k, v in righe) + "</table>")
    if per.get("reti") or per.get("domini"):
        parti.append("<p><b>%s</b> %s</p>" % (e(T("rl.scope")), e(", ".join(per.get("reti", []) + per.get("domini", [])))))

    # ---- sintesi
    parti.append("<h2>1. %s</h2>" % e(T("rl.summary")))
    parti.append("<div class='box'>" + "".join(
        "<div style='background:%s'><b>%d</b>%s</div>" % (COLORI[g], cnt[g], e(T("rl.sev." + g)))
        for g in M.GRAVITA) + "</div>")
    porte = sum(len(h["porte"]) for h in rac.host.values())
    parti.append("<p>%s</p>" % e(T("rl.summary_text", n=len(validi), host=len(rac.host), servizi=porte,
                                    crit=cnt["critica"], alte=cnt["alta"], cred=len(rac.credenziali))))
    fuori_host = sorted({r["host"] for r in validi if r["host"] and M.fuori_perimetro(r["host"])})
    if fuori_host:
        parti.append("<p class='nota'>%s %s</p>" % (e(T("rl.out_scope")), e(", ".join(fuori_host))))

    # ---- piano di rimedio
    parti.append("<h2>2. %s</h2><p>%s</p>" % (e(T("rl.plan")), e(T("rl.plan_sub"))))
    gruppi = {}
    for r in validi:
        if r["gravita"] == "info":
            continue
        k = (r["gravita"], titolo(r, T))
        gruppi.setdefault(k, []).append(r)
    righe = []
    for (g, tit), rr in sorted(gruppi.items(), key=lambda x: (M._ORDINE[x[0][0]], x[0][1])):
        entro = (oggi + _dt.timedelta(days=GIORNI[g])).strftime("%d/%m/%Y")
        dove = ", ".join(sorted({(x["host"] + (":" + x["porta"].split("/")[0] if x["porta"] else "")) for x in rr}))
        righe.append("<tr><td><span class='g' style='background:%s'>%s</span></td><td>%s<br><span class='k'>%s</span></td>"
                     "<td>%s</td><td>%s</td></tr>" % (COLORI[g], e(T("rl.sev." + g)), e(tit),
                                                      e(", ".join(x["codice"] for x in rr)), e(dove), e(entro)))
    parti.append("<table><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr>%s</table>" % (
        e(T("rl.col.sev")), e(T("rl.col.finding")), e(T("rl.col.where")), e(T("rl.col.by")),
        "".join(righe) or "<tr><td colspan=4>—</td></tr>"))

    # ---- reperti
    parti.append("<h2>3. %s</h2>" % e(T("rl.findings")))
    for r in validi:
        nomi = sorted(rac.host.get(r["host"], {}).get("nomi", []))
        st = rev.get(r["id"], {})
        meta = [("%s" % T("rl.col.where"), r["host"] + (":" + r["porta"] if r["porta"] else "") +
                 (" (" + ", ".join(nomi) + ")" if nomi else ""))]
        if r["cvss"] is not None:
            meta.append(("CVSS", "%.1f %s" % (r["cvss"], r["vettore"])))
        meta.append((T("rl.tools"), ", ".join(sorted(x for x in r["strumenti"] if x))))
        if st.get("stato"):
            meta.append((T("rl.review"), T("rl.st." + st["stato"].replace(" ", "_"))))
        blocco = ["<div class='rep' style='border-left-color:%s'><h3>%s · %s <span class='g' style='background:%s'>%s</span></h3>"
                  % (COLORI[r["gravita"]], e(r["codice"]), e(titolo(r, T)), COLORI[r["gravita"]], e(T("rl.sev." + r["gravita"])))]
        blocco.append("<table>" + "".join("<tr><th style='width:22%%'>%s</th><td>%s</td></tr>" % (e(k), e(v)) for k, v in meta) + "</table>")
        if r["descrizione"]:
            blocco.append("<p>%s</p>" % e(r["descrizione"]))
        if r["evidenza"]:
            blocco.append("<div class='k'>%s</div><pre>%s</pre>" % (e(T("rl.evidence")), e(r["evidenza"])))
        blocco.append("<p><b>%s</b> %s</p>" % (e(T("rl.fix")), e(rimedio(r, T))))
        if st.get("nota"):
            blocco.append("<p><b>%s</b> %s</p>" % (e(T("rl.note")), e(st["nota"])))
        if r["riferimenti"]:
            blocco.append("<p class='k'>%s %s</p>" % (e(T("rl.refs")), " · ".join(_rif(x) for x in sorted(r["riferimenti"]) if x)))
        fonti = ["%s <code>%s</code>" % (e(f), e(rac.fonti.get(f, {}).get("sha256", "")[:16])) for f in sorted(r["fonti"]) if f]
        blocco.append("<p class='k'>%s %s</p></div>" % (e(T("rl.sources")), "; ".join(fonti)))
        parti.append("".join(blocco))
    if not validi:
        parti.append("<p>%s</p>" % e(T("rl.none")))

    # ---- inventario
    parti.append("<h2>4. %s</h2>" % e(T("rl.inventory")))
    righe = []
    for ip in sorted(rac.host, key=lambda x: (len(x), x)):
        h = rac.host[ip]
        servizi = "<br>".join("%s %s %s %s" % (e(k), e(p["servizio"]), e(p["prodotto"]), e(p["versione"]))
                              for k, p in sorted(h["porte"].items(), key=lambda x: int(x[0].split("/")[0]) if x[0].split("/")[0].isdigit() else 0))
        righe.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            e(ip), e(", ".join(sorted(h["nomi"]))), e(h["os"]), servizi))
    parti.append("<table><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr>%s</table>" % (
        e(T("rl.col.host")), e(T("rl.col.names")), e(T("rl.col.os")), e(T("rl.col.services")),
        "".join(righe) or "<tr><td colspan=4>—</td></tr>"))

    # ---- credenziali
    if rac.credenziali:
        parti.append("<h2>5. %s</h2><p>%s</p>" % (e(T("rl.creds")), e(T("rl.creds_sub"))))
        parti.append("<table><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr>%s</table>" % (
            e(T("rl.col.host")), e(T("rl.col.service")), e(T("rl.col.user")), e(T("rl.col.pw")),
            "".join("<tr><td>%s:%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                e(c["host"]), e(c["porta"]), e(c["servizio"]), e(c["utente"]), e(c["password"]))
                for c in rac.credenziali)))

    # ---- attivita' dal registro
    lanci, fuori, (reg_ok, reg_msg) = _attivita(dal, al)
    parti.append("<h2>6. %s</h2><p>%s</p>" % (e(T("rl.activity")), e(T("rl.activity_sub"))))
    parti.append("<p><b>%s</b> %s</p>" % (e(T("rl.journal")), e("; ".join(reg_msg))))
    righe = ["<tr><td>%s</td><td>%s</td><td><code>%s</code></td><td>%s</td></tr>" % (
        e(v.get("utc", "")), e(v.get("strumento", "")), e((v.get("comando") or "")[:160]), e(v.get("esito", "")))
        for v in lanci[-300:]]
    parti.append("<table><tr><th>UTC</th><th>%s</th><th>%s</th><th>%s</th></tr>%s</table>" % (
        e(T("rl.col.tool")), e(T("rl.col.cmd")), e(T("rl.col.result")), "".join(righe) or "<tr><td colspan=4>—</td></tr>"))
    if fuori:
        parti.append("<p class='nota'>%s</p>" % e(T("rl.blocked", n=len(fuori))))

    # ---- copertura dei rilevamenti (Purple team), se c'e' un esercizio
    try:
        from nxs_purple import rapporto as _PT
        cap = _PT.capitolo_html(lingua, numero="7")
        if cap:
            parti.append(cap)
    except Exception:                                   # noqa: BLE001
        pass

    # ---- appendice
    parti.append("<h2>8. %s</h2><p>%s</p>" % (e(T("rl.method")), e(T("rl.method_text"))))
    parti.append("<table><tr><th>%s</th><th>%s</th><th>SHA-256</th></tr>%s</table>" % (
        e(T("rl.col.file")), e(T("rl.col.tool")),
        "".join("<tr><td>%s</td><td>%s</td><td><code>%s</code></td></tr>" % (e(f), e(v["strumento"]), e(v["sha256"]))
                for f, v in sorted(rac.fonti.items()))))
    if falsi:
        parti.append("<p><b>%s</b> %s</p>" % (e(T("rl.false_list")), e("; ".join(
            "%s (%s)" % (titolo(r, T), r["host"]) for r in falsi))))
    corpo = "\n".join(parti)
    doc = ("<!DOCTYPE html><html lang='%s'><head><meta charset='utf-8'><title>%s</title><style>%s</style></head>"
           "<body>%s</body></html>" % (lingua, e(T("rl.title")), _css(), corpo))
    return doc, {"reperti": validi, "falsi": falsi, "raccolta": rac, "conteggi": cnt}


def salva(lingua="it", cartella=None, dal=None, al=None, includi_info=True, dest=None):
    doc, dati = genera(lingua, cartella, dal, al, includi_info)
    M.cartella_rel().mkdir(parents=True, exist_ok=True)
    dest = dest or str(M.cartella_rel() / ("relazione-pentest-%s.html" % _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
    with open(dest, "w", encoding="utf-8") as f:
        f.write(doc)
    impronta = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    try:
        from nxs_profiles import registro
        registro.annota("relazione-pentest", file=os.path.abspath(dest), sha256=impronta,
                        reperti=len(dati["reperti"]), conteggi=dati["conteggi"], lingua=lingua)
    except Exception:                                   # noqa: BLE001
        pass
    return dest, impronta, dati
