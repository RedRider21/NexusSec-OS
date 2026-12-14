# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""LIVELLI GEOPOLITICI (2026-12-14). Si registrano in extra.py come geo7.

    fronte   DeepStateMap.Live: stato del terreno in Ucraina (occupato, zona
             grigia, liberato di recente) + direzioni d'attacco. SOLO questo:
             niente posizioni delle unita' ne' "territori" con etichette
             politiche che la fonte contiene. Fonte ucraina: lo dice il fumetto.
    avvisi   avvisi di viaggio UFFICIALI per Paese: USA (1-4), Canada (0-3),
             Germania (avviso totale/parziale), portati a una scala comune 1-5.
             La Farnesina non ha un livello numerico: la sua scheda si legge al
             clic (`farnesina()`, rotta /api/farnesina).
    crisi    zone di guerra e crisi: indice CALCOLATO da HORUS con regole fisse
             e spiegate nel fumetto (avvisi + scontri GDELT + ACLED se attivo +
             zone contese + fronte). Non e' una classificazione ufficiale.

Confini dei Paesi: Natural Earth 1:50m (pubblico dominio), scaricati una volta
e semplificati (~3 MB -> molto meno) in `horus-paesi.json`.
"""
import html
import json
import re
import time

from nxs_horus import extra, fonti

_S = {}
_NE = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
       "ne_50m_admin_0_countries.geojson")
# codici del Dipartimento di Stato che non sono ISO3 (o non esistono in Natural Earth)
_US_ALIAS = {"xks": "KOS", "xgz": "PSE", "xwb": "PSE"}
COLORI = {1: "#23d18b", 2: "#7bd88f", 3: "#ffb000", 4: "#ff6a2a", 5: "#b0003a"}
LIVELLI = {1: "Normale", 2: "Più attenzione", 3: "Riconsiderare o in parte sconsigliato",
           4: "Sconsigliati i viaggi non essenziali", 5: "Sconsigliato ogni viaggio"}
CRISI = {3: ("Guerra o conflitto armato", "#b0003a"), 2: ("Crisi grave", "#ff6a2a"),
         1: ("Tensione", "#ffd34d")}


# ---------------------------------------------------------------- Paesi
def _semplifica(geom, passo=0.01):
    """Arrotonda le coordinate e toglie i punti doppi: ~3 MB -> ~1 MB."""
    def anello(r):
        out = []
        for p in r:
            q = [round(p[0] / passo) * passo, round(p[1] / passo) * passo]
            q = [round(q[0], 3), round(q[1], 3)]
            if not out or out[-1] != q:
                out.append(q)
        return out if len(out) >= 4 else None

    def poligono(pg):
        rr = [a for a in (anello(r) for r in pg) if a]
        return rr if rr else None

    if geom["type"] == "Polygon":
        pg = poligono(geom["coordinates"])
        return {"type": "Polygon", "coordinates": pg} if pg else None
    if geom["type"] == "MultiPolygon":
        mp = [p for p in (poligono(pg) for pg in geom["coordinates"]) if p]
        return {"type": "MultiPolygon", "coordinates": mp} if mp else None
    return None


def paesi(cd):
    """Elenco dei Paesi con geometria semplificata (cache su file, 90 giorni)."""
    hit = _S.get("paesi")
    if hit:
        return hit
    f = cd / "horus-paesi.json"
    try:
        d = json.loads(f.read_text())
        if time.time() - d.get("ts", 0) < 90 * 86400 and d.get("paesi"):
            _S["paesi"] = d["paesi"]
            return d["paesi"]
    except (OSError, ValueError):
        d = None
    S = _S["S"]
    ne = S._fetch(_NE, timeout=90)
    out = []
    for ft in ne.get("features") or []:
        p = ft.get("properties") or {}
        g = _semplifica(ft.get("geometry") or {})
        if not g:
            continue
        a3 = p.get("ADM0_A3") or p.get("ISO_A3_EH") or ""
        out.append({"a3": a3, "iso3": p.get("ISO_A3_EH") or a3,
                    "a2": (p.get("ISO_A2_EH") or "").replace("-99", ""),
                    "nome": p.get("NAME_IT") or p.get("NAME") or a3,
                    "nomi": sorted({str(p.get(k) or "").lower() for k in
                                    ("NAME", "NAME_LONG", "ADMIN", "SOVEREIGNT", "NAME_EN", "BRK_NAME")} - {""}),
                    "g": g})
    try:
        cd.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"ts": time.time(), "paesi": out}))
    except OSError:
        pass
    _S["paesi"] = out
    return out


def _dati(fid, fetch, cd):
    """Dati di un altro livello extra anche se e' lento (SLOW): cache in RAM,
    poi su file, altrimenti lo costruisce adesso (siamo gia' in sottofondo)."""
    hit = extra._CACHE.get(fid)
    if hit and time.time() - hit[0] < extra.TTL.get(fid, 900):
        return hit[1]
    if fid in extra.SLOW:
        ts, d = extra._file_cache(cd, fid)
        if d is not None and time.time() - ts < extra.TTL.get(fid, 900):
            return d
        return extra._build(fid, fetch, cd)
    return extra.get(fid, fetch, cd)


# ---------------------------------------------------------------- fronte
_STATI = {"occupied": ("Occupato", "#e5213a", 0.4, None),
          "unknown": ("Zona grigia o non chiara", "#bcaaa4", 0.3, "4 3"),
          "dismissed": ("Liberato di recente", "#23d18b", 0.3, None)}


def _area_km2(anello):
    import math
    if len(anello) < 3:
        return 0
    lat0 = math.radians(sum(p[1] for p in anello) / len(anello))
    s = 0.0
    for (x1, y1, *_), (x2, y2, *_) in zip(anello, anello[1:] + anello[:1]):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2 * 111.32 * 111.32 * math.cos(lat0)


def _fronte(_fetch, _cd):
    S = _S["S"]
    d = S._fetch("https://deepstatemap.live/api/history/last", timeout=60)
    quando = d.get("datetime") or ""
    if not quando and d.get("id"):
        quando = time.strftime("%d/%m/%Y %H:%M", time.localtime(int(d["id"])))
    feats = []
    for f in (d.get("map") or {}).get("features") or []:
        g = f.get("geometry") or {}
        nome = ((f.get("properties") or {}).get("name") or "").split("///")[-1].strip()
        if g.get("type") == "Point" and nome == "geoJSON.status.attack_direction":
            feats.append({"type": "Feature", "geometry": g, "properties": {
                "t": "Direzione d'attacco",
                "rows": [["Aggiornato", quando], ["Fonte", "DeepStateMap.Live"]],
                "c": "#ffb000", "r": 4}})
            continue
        m = re.match(r"geoJSON\.status\.(occupied|unknown|dismissed)", nome)
        if not m or g.get("type") not in ("Polygon", "MultiPolygon"):
            continue                       # unita', "territori" politici: esclusi
        stato, col, fo, dash = _STATI[m.group(1)]
        anelli = [g["coordinates"][0]] if g["type"] == "Polygon" else [p[0] for p in g["coordinates"]]
        km2 = sum(_area_km2(a) for a in anelli)
        feats.append({"type": "Feature", "geometry": g, "properties": {
            "t": stato,
            "rows": [["Stato", stato], ["Aggiornato", quando],
                     ["Superficie", "%s km²" % format(int(round(km2, -1)), ",").replace(",", " ")],
                     ["Fonte", "DeepStateMap.Live"],
                     ["Nota", "Fonte ucraina indipendente: è il punto di vista di una parte, "
                              "confrontala con le notizie e con ACLED."]],
            "c": col, "fo": fo, "dash": dash, "w": 2 if m.group(1) == "occupied" else 1.5}})
    if not feats:
        raise RuntimeError("DeepStateMap: nessun dato")
    return extra._fc(feats, attribution="DeepStateMap.Live")


# ---------------------------------------------------------------- avvisi
def _us(S):
    t = S._http_text("https://travel.state.gov/_res/rss/TAsTWs.xml", timeout=40)
    per3, fips = {}, {}
    for it in re.findall(r"<item>(.*?)</item>", t, re.S):
        ti = re.search(r"<title>(.*?)</title>", it, re.S)
        li = re.search(r"<link>(.*?)</link>", it, re.S)
        lv = re.search(r"Level (\d)", ti.group(1) if ti else "")
        c3 = re.search(r"destination\.([a-z0-9-]+)\.html", li.group(1) if li else "")
        fi = re.search(r"<dc:identifier>(\w+),", it)
        if not (lv and c3):
            continue
        a3 = _US_ALIAS.get(c3.group(1), c3.group(1).upper())
        n = int(lv.group(1))
        if n > per3.get(a3, {}).get("n", 0):
            per3[a3] = {"n": n, "url": html.unescape(li.group(1).strip())}
        if fi and len(fi.group(1)) == 2:
            fips.setdefault(fi.group(1), a3)
    return per3, fips


def _ca(S):
    d = json.loads(S._http_text("https://data.international.gc.ca/travel-voyage/index-alpha-eng.json",
                                timeout=40)).get("data") or {}
    out = {}
    for a2, v in d.items():
        st = v.get("advisory-state")
        if st is None:
            continue
        slug = (v.get("eng") or {}).get("url-slug") or ""
        out[a2] = {"n": int(st), "parti": bool(v.get("has-regional-advisory")),
                   "url": "https://travel.gc.ca/destinations/" + slug if slug else "https://travel.gc.ca/"}
    return out


def _de(S):
    d = json.loads(S._http_text("https://www.auswaertiges-amt.de/opendata/travelwarning",
                                timeout=40)).get("response") or {}
    out = {}
    for v in d.values():
        if isinstance(v, dict) and v.get("countryCode"):
            out[v["countryCode"]] = {"tot": bool(v.get("warning")),
                                     "parz": bool(v.get("partialWarning"))}
    return out


def _avvisi(_fetch, cd):
    S = _S["S"]
    errori = []
    try:
        us, fips = _us(S)
    except Exception as e:                    # noqa: BLE001 - un governo giu' non ferma gli altri
        us, fips = {}, {}
        errori.append("USA: %s" % str(e)[:60])
    try:
        ca = _ca(S)
    except Exception as e:                    # noqa: BLE001
        ca = {}
        errori.append("Canada: %s" % str(e)[:60])
    try:
        de = _de(S)
    except Exception as e:                    # noqa: BLE001
        de = {}
        errori.append("Germania: %s" % str(e)[:60])
    if not (us or ca or de):
        raise RuntimeError("avvisi di viaggio non raggiungibili (%s)" % "; ".join(errori))
    feats = []
    for p in paesi(cd):
        righe, lv, links = [], {}, []
        u = us.get(p["a3"]) or us.get(p["iso3"])
        if u:
            lv["us"] = {1: 1, 2: 2, 3: 3, 4: 5}.get(u["n"], 1)
            links.append(["USA: pagina ufficiale", u["url"]])
        c = ca.get(p["a2"])
        if c:
            n = {0: 1, 1: 2, 2: 4, 3: 5}.get(c["n"], 1)
            if c["parti"] and n < 3:
                n = 3
            lv["ca"] = n
            links.append(["Canada: pagina ufficiale", c["url"]])
        g = de.get(p["a2"])
        if g:
            lv["de"] = 5 if g["tot"] else (3 if g["parz"] else 1)
        if not lv:
            continue
        mx = max(lv.values())
        righe.append(["Livello", LIVELLI[mx]])
        for k, nome in (("us", "USA"), ("ca", "Canada"), ("de", "Germania")):
            if k in lv:
                righe.append([nome, LIVELLI[lv[k]]])
        righe.append(["Italia (Farnesina)", "si legge al clic: pulsante qui sotto"])
        feats.append({"type": "Feature", "geometry": p["g"], "properties": {
            "t": p["nome"], "rows": righe, "links": links, "c": COLORI[mx], "fo": 0.42, "w": 1,
            "far": p["iso3"] if len(p["iso3"]) == 3 else p["a3"], "a3": p["a3"], "lv": lv}})
    return extra._fc(feats, fips=fips, errori=errori)


# ---------------------------------------------------------------- Farnesina
_FAR = {}


def _testo(h):
    t = re.sub(r"<[^>]+>", " ", h or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def farnesina(iso3):
    """Frase chiave della scheda di Viaggiare Sicuri (sezione Sicurezza / In primo
    piano) + notizie «Ultima ora» del Paese. Cache 6 ore."""
    iso3 = re.sub(r"[^A-Z]", "", (iso3 or "").upper())[:3]
    if len(iso3) != 3:
        return {"error": "codice Paese non valido"}
    hit = _FAR.get(iso3)
    if hit and time.time() - hit[0] < 6 * 3600:
        return hit[1]
    S = _S["S"]
    base = "https://www.viaggiaresicuri.it"
    out = {"paese": iso3, "url": base + "/find-country/country/" + iso3, "livello": "", "frase": "", "ultima": []}
    try:
        d = json.loads(S._http_text(base + "/schede_paese/%s.json" % iso3, timeout=30))
    except Exception as e:                    # noqa: BLE001
        out["error"] = "scheda non disponibile (%s)" % str(e)[:80]
        return out
    testi = []
    for sez in ("infoPrimopiano", "infoSicurezza"):
        for nodo in ((d.get(sez) or {}).get("nodi") or {}).values():
            testi.append(_testo(nodo.get("contenuto")))
    frasi = [f.strip() for t in testi for f in re.split(r"(?<=[.;])\s+", t) if "sconsigli" in f.lower()]
    tutti = [f for f in frasi if re.search(r"qualsiasi titolo|tutti i viaggi|ogni viaggio|qualunque titolo", f, re.I)]
    if tutti:
        out["livello"], out["frase"] = "Sconsigliati i viaggi a qualsiasi titolo (in tutto o in parte del Paese)", tutti[0]
    elif frasi:
        out["livello"], out["frase"] = "Alcuni viaggi o zone sconsigliati", frasi[0]
    else:
        out["livello"] = "Nessuno sconsiglio nella scheda"
    out["frase"] = out["frase"][:400]
    out["aggiornata"] = (d.get("updateDate") or "")[:10]
    try:
        m = json.loads(S._http_text(base + "/marker/marker_%s.json" % iso3, timeout=30))
        notizie = [x for x in (m if isinstance(m, list) else [])
                   if x.get("tipologia") == "ultimaora" and x.get("tsModifica")]
        for x in notizie[:3]:
            ts = x.get("tsModifica")
            out["ultima"].append({"titolo": _testo(x.get("titolo"))[:200],
                                  "data": time.strftime("%d/%m/%Y", time.localtime(int(ts))) if ts else ""})
    except Exception:                         # noqa: BLE001 - le notizie sono un di piu'
        pass
    _FAR[iso3] = (time.time(), out)
    return out


# ---------------------------------------------------------------- crisi
def _storico(cd, ora):
    """Notizie di scontri per Paese nelle ultime 24 ore: GDELT da' solo l'ultima
    ora, quindi HORUS tiene una riga per ora in `horus-crisi-storico.json`
    (resta fra un avvio e l'altro se c'e' la persistenza). -> (somma, ore)."""
    f = cd / "horus-crisi-storico.json"
    try:
        st = json.loads(f.read_text())
    except (OSError, ValueError):
        st = {}
    adesso = int(time.time() // 3600)
    st[str(adesso)] = ora
    st = {k: v for k, v in st.items() if adesso - int(k) < 24}
    try:
        cd.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(st))
    except OSError:
        pass
    somma = {}
    for v in st.values():
        for a3, n in v.items():
            somma[a3] = somma.get(a3, 0) + n
    return somma, len(st)


def _crisi(fetch, cd):
    av = _dati("avvisi", fetch, cd)
    fips = av.get("fips") or {}
    per = {}                                  # a3 -> conteggi
    for f in av.get("features") or []:
        p = f["properties"]
        lv = p.get("lv") or {}
        per[p["a3"]] = {"nome": p["t"], "gov": len(lv), "n5": sum(1 for v in lv.values() if v >= 5),
                        "n4": sum(1 for v in lv.values() if v >= 4), "max": max(lv.values()) if lv else 0,
                        "scontri": 0, "acled": 0, "contese": [], "fronte": False, "g": f["geometry"]}
    tutti = {p["a3"]: p for p in paesi(cd)}
    nomi = {n: p["a3"] for p in tutti.values() for n in p["nomi"]}

    def voce(a3):
        if a3 not in per and a3 in tutti:
            p = tutti[a3]
            per[a3] = {"nome": p["nome"], "gov": 0, "n5": 0, "n4": 0, "max": 0, "scontri": 0,
                       "acled": 0, "contese": [], "fronte": False, "g": p["g"]}
        return per.get(a3)

    fonti_usate = ["avvisi di viaggio (USA, Canada, Germania)"]
    ore = 0
    try:
        ora = {}
        for f in (_dati("conflitti", fetch, cd).get("features") or []):
            p = f.get("properties") or {}
            a3 = fips.get(p.get("cc") or "")
            if a3:
                ora[a3] = ora.get(a3, 0) + int(p.get("nn") or 1)
        somma, ore = _storico(cd, ora)
        for a3, n in somma.items():
            v = voce(a3)
            if v:
                v["scontri"] = n
        fonti_usate.append("GDELT")
    except Exception:                         # noqa: BLE001
        pass
    if fonti.attivo("acled") or fonti.chiave("acled"):
        try:
            for f in (_dati("acled", fetch, cd).get("features") or []):
                paese = dict((f.get("properties") or {}).get("rows") or []).get("Paese") or ""
                v = voce(nomi.get(str(paese).lower(), ""))
                if v:
                    v["acled"] += 1
            fonti_usate.append("ACLED")
        except Exception:                     # noqa: BLE001
            pass
    try:
        for f in (_dati("contese", fetch, cd).get("features") or []):
            p = f.get("properties") or {}
            amm = dict(p.get("rows") or []).get("Amministrata da") or ""
            v = voce(nomi.get(str(amm).lower(), ""))
            if v and len(v["contese"]) < 3:
                v["contese"].append(p.get("t") or "")
    except Exception:                         # noqa: BLE001
        pass
    try:
        if _dati("fronte", fetch, cd).get("features"):
            v = voce("UKR")
            if v:
                v["fronte"] = True
    except Exception:                         # noqa: BLE001
        pass
    feats = []
    for a3, v in per.items():
        violenza = v["scontri"] >= 10 or v["acled"] >= 20
        if v["n5"] >= 2 and (violenza or v["fronte"]):
            liv = 3
        elif v["n5"] >= 2 or (v["n5"] >= 1 and violenza):
            liv = 2
        elif v["n5"] >= 1 or v["n4"] >= 2 or (v["max"] >= 3 and violenza):
            liv = 1
        else:
            continue
        nome, col = CRISI[liv]
        righe = [["Livello", nome],
                 ["Governi che sconsigliano ogni viaggio", "%d / %d" % (v["n5"], v["gov"])],
                 ["Notizie di scontri (ultime 24 ore)", v["scontri"]]]
        if ore and ore < 24:
            righe.append(["Ore di notizie raccolte finora", ore])
        if "ACLED" in fonti_usate:
            righe.append(["Eventi verificati ACLED (30 giorni)", v["acled"]])
        if v["fronte"]:
            righe.append(["Linea del fronte", "sì"])
        if v["contese"]:
            righe.append(["Zone contese", ", ".join(v["contese"])])
        righe.append(["Nota", "Indice calcolato da HORUS con regole fisse: non è una classificazione ufficiale."])
        feats.append({"type": "Feature", "geometry": v["g"], "properties": {
            "t": v["nome"], "rows": righe, "c": col, "fo": 0.45, "w": 1, "far": a3}})
    return extra._fc(feats, fonti=fonti_usate)


def aggancia(S):
    _S["S"] = S
    extra.BUILDERS.update(fronte=_fronte, avvisi=_avvisi, crisi=_crisi)
    extra.TTL.update(fronte=6 * 3600, avvisi=12 * 3600, crisi=1800)
    extra.SLOW.update({"fronte", "avvisi", "crisi"})
    for fid in ("fronte", "avvisi", "crisi"):
        S.FEEDS[fid] = {"url": "", "kind": "extra"}
