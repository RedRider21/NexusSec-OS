# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""NUOVI LIVELLI DELLA MAPPA (punto A7, 2026-12). Si registrano in extra.py
(stessa cache, stesso formato uniforme) con `aggancia(S)`.

    conflitti   GDELT 2.0 Events: scontri, attacchi e violenza di massa
                dell'ultima ora (CAMEO 18/19/20), dalle notizie del mondo.
                Gratuito, senza chiave. Sono NOTIZIE geolocalizzate, non
                eventi verificati: lo dice anche il fumetto.
    acled       ACLED: conflitti e proteste VERIFICATI da ricercatori (30 gg).
                Gratuito con account myACLED (accesso dal Centro di Controllo).
    contese     Natural Earth: zone contese e separatiste (pubblico dominio).

Porti (Wikidata) e telecamere del Quebec stanno nel server (stessi
meccanismi di basi militari e telecamere); l'AIS satellitare a pagamento
in fonti.py.
"""
import csv
import io
import time
import zipfile

from nxs_horus import extra, fonti

RED, ORANGE = "#ff3b5c", "#ff9f1c"
_CAMEO = {"18": ("Aggressione", ORANGE), "19": ("Combattimenti", "#ff6b3b"), "20": ("Violenza di massa", RED)}
_S = {}


def _conflitti(_fetch, _cd):
    S = _S["S"]
    last = S._fetch_text("https://data.gdeltproject.org/gdeltv2/lastupdate.txt", timeout=30)
    url = next((l.split()[-1] for l in last.splitlines() if l.strip().endswith(".export.CSV.zip")), "")
    if not url:
        raise RuntimeError("GDELT: elenco aggiornamenti vuoto")
    ts = url.rsplit("/", 1)[-1][:14]
    t0 = time.mktime(time.strptime(ts, "%Y%m%d%H%M%S"))
    # ultima ora = 4 file da 15 minuti
    urls = ["https://data.gdeltproject.org/gdeltv2/%s.export.CSV.zip"
            % time.strftime("%Y%m%d%H%M%S", time.localtime(t0 - 900 * i)) for i in range(4)]
    punti = {}
    for u in urls:
        try:
            raw = S._fetch_bytes(u, timeout=60)
        except Exception:                     # noqa: BLE001 - un file mancante non ferma gli altri
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            testo = z.read(z.namelist()[0]).decode("utf-8", "replace")
        for r in csv.reader(io.StringIO(testo), delimiter="\t"):
            if len(r) < 61 or r[28] not in _CAMEO:
                continue
            try:
                lat, lon = float(r[56]), float(r[57])
            except ValueError:
                continue
            k = (round(lat, 2), round(lon, 2))
            p = punti.setdefault(k, {"n": 0, "art": 0, "root": r[28], "luogo": r[52], "paese": r[53],
                                     "attori": set(), "fonti": [], "tipo_geo": r[51]})
            p["n"] += 1
            try:
                p["art"] += int(r[33] or 0)
            except ValueError:
                pass
            if r[28] > p["root"]:
                p["root"] = r[28]
            for a in (r[6], r[16]):
                if a and len(p["attori"]) < 6:
                    p["attori"].add(a.title())
            if r[60] and r[60] not in p["fonti"] and len(p["fonti"]) < 4:
                p["fonti"].append(r[60])
    feats = []
    for (lat, lon), p in sorted(punti.items(), key=lambda kv: -kv[1]["art"])[:1500]:
        nome, col = _CAMEO[p["root"]]
        solo_paese = p["tipo_geo"] == "1"
        feats.append(extra._pt(lon, lat, {
            "t": "%s: %s" % (nome, p["luogo"] or "?"),
            "rows": [["Tipo (CAMEO)", nome], ["Notizie", p["n"]], ["Articoli", p["art"]],
                     ["Attori citati", ", ".join(sorted(p["attori"])) or "-"],
                     ["Posizione", "solo il Paese (approssimata)" if solo_paese else p["luogo"]],
                     ["Attenzione", "notizie geolocalizzate in automatico, non eventi verificati"],
                     ["Fonte", "GDELT Project (ultima ora)"]],
            "links": [["Articolo %d" % (i + 1), u] for i, u in enumerate(p["fonti"])],
            "c": col, "r": 3 if solo_paese else min(12, 4 + p["art"] // 5),
            "cc": p["paese"], "nn": p["n"]}))
    return extra._fc(feats)


_ACLED_COL = {"Battles": RED, "Explosions/Remote violence": ORANGE, "Violence against civilians": "#ff5ac8",
              "Protests": "#4cc9f0", "Riots": "#ffd166", "Strategic developments": "#8aa0ad"}
_ACLED_IT = {"Battles": "Battaglie", "Explosions/Remote violence": "Esplosioni / violenza a distanza",
             "Violence against civilians": "Violenza contro civili", "Protests": "Proteste",
             "Riots": "Rivolte", "Strategic developments": "Sviluppi strategici"}


def _acled(_fetch, _cd):
    S = _S["S"]
    tok = fonti.acled_token(S)
    if not tok:
        raise RuntimeError("serve l'accesso gratuito ACLED: Centro di Controllo → Canali dati di HORUS")
    oggi = time.strftime("%Y-%m-%d")
    da = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 30 * 86400))
    campi = "event_id_cnty|event_date|event_type|sub_event_type|actor1|actor2|country|location|latitude|longitude|fatalities|notes|source"
    d = S._fetch("https://acleddata.com/api/acled/read?_format=json&limit=5000&event_date=%s|%s"
                 "&event_date_where=BETWEEN&fields=%s" % (da, oggi, campi),
                 headers={"Authorization": "Bearer " + tok}, timeout=90)
    feats = []
    for e in d.get("data") or []:
        try:
            lat, lon = float(e["latitude"]), float(e["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        tipo = e.get("event_type") or ""
        try:
            morti = int(e.get("fatalities") or 0)
        except ValueError:
            morti = 0
        feats.append(extra._pt(lon, lat, {
            "t": "%s: %s" % (_ACLED_IT.get(tipo, tipo), e.get("location") or ""),
            "rows": [["Data", e.get("event_date")], ["Tipo", _ACLED_IT.get(tipo, tipo)],
                     ["Dettaglio", e.get("sub_event_type")], ["Attore 1", e.get("actor1")],
                     ["Attore 2", e.get("actor2") or "-"], ["Vittime", morti], ["Paese", e.get("country")],
                     ["Note", (e.get("notes") or "")[:300]], ["Fonte", "ACLED (%s)" % (e.get("source") or "")[:80]]],
            "c": _ACLED_COL.get(tipo, "#8aa0ad"), "r": min(12, 4 + morti // 3)}))
    return extra._fc(feats, attribution="ACLED, acleddata.com")


def _contese(_fetch, _cd):
    S = _S["S"]
    d = S._fetch("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
                 "ne_50m_admin_0_breakaway_disputed_areas.geojson", timeout=60)
    feats = []
    for f in d.get("features") or []:
        p = f.get("properties") or {}
        nome = p.get("NAME_IT") or p.get("NAME") or p.get("BRK_NAME") or "Zona contesa"
        nota = p.get("NOTE_BRK") or p.get("NOTE_ADM0") or ""
        feats.append({"type": "Feature", "geometry": f.get("geometry"), "properties": {
            "t": nome,
            "rows": [["Amministrata da", p.get("ADMIN") or p.get("SOVEREIGNT") or "-"],
                     ["Nota", nota or "-"], ["Fonte", "Natural Earth (pubblico dominio)"]],
            "c": "#ffb000"}})
    return extra._fc(feats)


def aggancia(S):
    _S["S"] = S
    extra.BUILDERS.update(conflitti=_conflitti, acled=_acled, contese=_contese)
    extra.TTL.update(conflitti=900, acled=6 * 3600, contese=30 * 86400)
    extra.SLOW.add("contese")
    for fid in ("conflitti", "acled", "contese"):
        S.FEEDS[fid] = {"url": "", "kind": "extra"}
